# llm-wiki-governance

一套多代理人的**知識提煉（distillation）pipeline**，把你的原始筆記、對話存檔與草稿，
編譯成一份**經過策展、彼此互聯的 wiki**——並由一個獨立的**跨家族 critic**
（不同模型家族互相對抗審查）作為品質閘門，任何內容寫入前都要先通過它。

> English version: [README.md](README.md)

---

## 從 Karpathy 的 LLM Wiki 出發

2026 年 4 月，[Andrej Karpathy 發布了一份 gist](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f)，
提出一個簡單但有力的想法：與其每次查詢都用 RAG 重新推導答案，不如讓 LLM
**持續維護一份 wiki**——隨著新來源進來，增量地建立並交叉連結頁面。

> *"Obsidian is the IDE; the LLM is the programmer; the wiki is the codebase."*
> — Karpathy

這份 gist 定義了三個操作（`ingest`、`query`、`lint`）、一個 `raw/ → wiki/` 的扁平資料夾
配置，以及一組頁面型態。短短幾週內，GitHub 上就出現了 **12 個以上的獨立實作**——
從 nashsu 的圖譜路線（10k+ stars）、synthadoc 的 cron 自動化，到 link 的新鮮度狀態機。

**它們的共同弱點**：幾乎全部都只跑一次 LLM pass（或兩步式 chain-of-thought）。
模型讀你的來源、寫出 wiki 頁、然後結束。沒有對抗式審查、沒有分析與寫入的隔離、
也沒有任何機制去檢查產出是否忠於原文。結果通常**看起來**很稱職——
但那是**摘要（summary），不是編譯（compilation）**。

### Compile, not summarize（這是本專案的核心）

> 📊 **Slide 2**

![Compile, not summarize](docs/images/slide-compile-not-summarize.png)

這是本專案的核心主張，也是它和多數 LLM Wiki 實作分道揚鑣的地方——
**Karpathy 從未把 LLM 定位成 compiler，「編譯而非摘要」是我們點出並實作的差異。**

摘要是有損壓縮——它抓到大意，卻丟掉了結構、細節與推理鏈。同一份來源丟進摘要器
跑兩次，你會得到「平均的平均」——這正是 AI 研究圈所說的
**Degeneration of Thought（思維退化）**（Liang et al., 2023）。

編譯則是有結構的拆解。就像真正的編譯器，它會：

1. **Parse（解析）**——把來源拆成有型別的 claim（Reader 把每條 claim 錨定回原文行）
2. **Differentiate（差異化）**——對照既有知識（Comparator 標出相同／不同／矛盾）
3. **Route（路由）**——把材料導向正確的頁面型態，附帶精確的執行計畫（Distiller）
4. **Adversarially verify（對抗驗證）**——用**不同模型家族**對照原文審查產出（Critic）

產出會保留原文的論證結構，claim 仍錨定在來源，矛盾被標示出來、而不是被平均掉。

---

## 知識庫結構（Vault Topology）

> 📊 **Slide 3**

![Vault Topology](docs/images/slide-vault-topology.png)

這裡畫的是**你的知識庫（LLM wiki vault）**的資料夾結構——不是本專案 repo 的結構。
它有嚴格的資料隔離：原始素材往內流，只有受治理的 Stage B 寫入才會碰到策展後的 wiki。

```
your-vault/
├── context/            身分層 — 關於你、你的專案、慣例（永遠載入，pipeline 不寫）
├── raw/                外部素材 — 文章、逐字稿、網頁剪藏
│   └── example-note.md     （不可變 IMMUTABLE — pipeline 只讀，不改內容）
├── dialogs/            AI 對話存檔 — 值得留下的討論
├── writings/           你自己的寫作 — 靈感、草稿、spec
├── wiki/               AI 策展的知識（編譯產物，Stage B 才寫得進來）
│   ├── sources/            「這個來源說了什麼」（與一個 raw/ 項目 1:1）
│   ├── concepts/           「這個概念是什麼意思」（可重用的框架）
│   ├── entities/           「這個東西是什麼」（人、工具、組織）
│   ├── syntheses/          「我跨來源得到什麼結論」（跨來源論證）
│   ├── index.md            內容地圖 — AI 查詢時的第一份讀物
│   ├── log.md              機械式稽核軌跡
│   └── tags.md             受控的 tag 詞彙表
├── _governance/        治理候選佇列（非 wiki 內容；待合併／拆分／重構的頁面排在這）
├── _proposals/         （執行時產生）每次 run 的暫存提案 + STATUS.md，run 結束才刪
├── _campaigns/         （執行時產生）批次 campaign 的綁定裁決與分波計畫
├── .vault-meta.toml    每個 vault 一份的設定檔（tool-neutral，Claude／Codex 共用）
└── CLAUDE.md           AI session 的根入口（Codex 則為 AGENTS.md）
```

| 資料夾 | 角色 | 誰寫 | 隔離規則 |
|---|---|---|---|
| `raw/` | 外部素材（文章、逐字稿、剪藏） | 你（web clipper、手動） | **不可變**——pipeline 只翻 `ingested:` 旗標 |
| `dialogs/` | AI 對話存檔 | 你／AI（經同意） | 被 `/ingest` 當素材讀 |
| `writings/` | 你的寫作、草稿、spec | 你 | 被 `/ingest` 當素材讀 |
| `wiki/` | 策展後的知識圖譜 | **只有 Stage B**（受閘門控制） | AI 擁有；受頁面型態規則治理 |
| `context/` | 身分層（關於你、慣例） | 你 | 永遠載入，pipeline 不寫 |
| `_governance/` | 待合併／拆分／重構的候選 | `/lint` 或 Comparator 歸檔 | 由 `/lint governance` 消化 |
| `_proposals/` `_campaigns/` | 執行期暫存（提案、campaign 狀態） | pipeline 執行時自建 | 底線開頭＝非 Obsidian 內容；不被 ingest／query 掃描 |

### 四大知識型態（Epistemic Matrix）

> 📊 **Slide 4**

![Epistemic Matrix](docs/images/slide-epistemic-matrix.png)

不是所有知識都同一種。wiki 強制區分四種頁面型態，每種都有自己的 hard gate：

| 型態 | 回答 | 一頁 = | Hard gate |
|---|---|---|---|
| **sources/** | 「誰、在何時、說了什麼」 | 一份原始來源的提煉 | 必須有錨定的 claim 與證據等級 |
| **concepts/** | 「這個抽象概念是什麼意思」 | 一個概念／框架／原則 | 必須界定範圍邊界；需要 TL;DR |
| **entities/** | 「這個具體的東西是什麼」 | 一個人／組織／工具／產品 | 必須是原子事實；無來源不得帶觀點 |
| **syntheses/** | 「我跨來源下了什麼結論」 | 一個跨來源論證或決策 | 必須引用 2+ 來源；陳述決策理由 |

這不是隨意的分類學，而是一道**認識論邊界**：source 頁永遠不能帶無來源的結論；
concept 頁永遠不能宣稱自己是某個特定人的觀點。型態系統在結構層級就擋掉了「範疇錯誤」。

---

## 鐵律：Stage A／Stage B 絕對隔離

> 📊 **Slide 5**

![Stage A / Stage B](docs/images/slide-stage-ab-isolation.png)

這是不可妥協的設計不變式：**Stage A（分析）唯讀；只有受閘門控制的 Stage B 寫入。**

五個 AI 代理人分析你的來源、在 `_proposals/` 底下產出提案、彼此辯論品質——
但它們**沒有一個碰得到你的 wiki**。寫入只發生在以下兩種情況之後：

- **Supervised 模式**：人逐項審查並核准，或
- **Autonomous 模式**：該 tier 的 critic 閘門通過（deep 為跨家族），有爭議的項目自動延後，
  git revert 作為最後防線。

寫入授權機制（`lib/write_auth.py`）會在 Stage B 進入時產生一份加密 manifest，
每次寫檔前先驗證。沒有任何分析流程能直接污染策展後的知識庫。

---

## 萃取引擎：5 角色多代理人管線

> 📊 **Slide 6**

![Extraction Pipeline](docs/images/slide-extraction-pipeline.png)

不是用一個 prompt 同時讀又寫，而是把萃取拆成五個各司其職、有嚴格交接合約的角色：

| 角色 | 做什麼 | 為什麼要獨立 |
|---|---|---|
| **Question** | 拆解「這頁最終要回答什麼」（5W1H + Socratic 提問 + 充分性判定） | 在讀之前先定錨——避免確認偏誤 |
| **Reader** | 產出錨定的 claim 清單，每條標證據型別（直述／推論／作者觀點），並附 R-ID 回指原文 | 鑑識式閱讀，不是摘要——每條 claim 都可溯源 |
| **Comparator** | 把新材料對照既有 wiki 頁：相同／不同／新增／矛盾／邊界 | 找出「會改變決策」的東西，而不只是「新的」東西 |
| **Distiller** | 路由材料（新頁／更新／合併／拆分／忽略）並起草，附精確執行計畫 | 路由精準——能更新就不另開新頁 |
| **Critic** | 對照 15 條 reject 條件對抗式審查草稿，預設「這頁不該過」 | 假設失敗——在寫入前先試圖打破產出 |

> **「拒絕一次性生成。透過分工強制進行拆解——錨定、差異化與對抗性驗證。」**

---

## 跨家族對抗審查 Cross-Family Critic（招牌特色）

> 📊 **Slide 10**

![Cross-Family Critic](docs/images/slide-cross-family-critic.png)

多數「AI 審自己作業」的設計，是叫同一個模型批評自己。這套 pipeline 把審查交給
**不同的模型家族**——獨立性來自家族差異，而非對同一組權重重新下 prompt。

deep tier 的對抗審查是這樣運作的：

1. **起草方（同家族 Critic）**先審——抓結構與規則合規問題
2. **跨家族 Critic**（不同模型家族：`codex` / `gemini` / `claude` analyzer）獨立審同一份產出
   ——抓同家族會漏掉的盲點
3. **仲裁者（Moderator）**調和兩邊裁決——但有一條鐵則：
   **絕不把致命發現平均掉（never average away a critical finding）**。
   若兩個 critic 在某個 blocking 問題上不一致，從嚴者勝。

這就是在防 **Degeneration of Thought**——模型審查自己產出時，會趨向「聽起來合理、
但其實不忠於原文」的文字。實務上，跨家族 critic 一再抓到同家族審查漏掉的問題
（over-claim、誤植來源、細微的邊界違規）。

當沒有跨家族 critic 可用時，行為可設定：

| `critic.gate.cross_family_unavailable` | 行為 |
|---|---|
| `downgrade`（預設） | 降級到較輕的 tier（deep → medium） |
| `block` | 從嚴——沒有跨家族審查就拒絕寫入 |

---

## 萃取分級 Extraction Tiers

> 📊 **Slide 11**

![Extraction Tiers](docs/images/slide-extraction-tiers.png)

你可以選擇提煉深度（這是一個成本上限），預設為 `deep`：

| Tier | 管線 | Critic | 何時用 |
|---|---|---|---|
| **fast** | 單次 pass | 無 | 簡單筆記、低風險的剪藏 |
| **medium** | 完整 5 角色 | 一個同家族 critic | 一般文章、中等複雜度 |
| **deep** | 完整 5 角色 | 跨家族 critic + 仲裁者 | 高價值來源、必須忠實 |

**單向棘輪（ratchet）**：tier 只能升、不能降。`depth: shallow` 的頁面是「待重新提煉」
的候選；`depth: deep` 的頁面則是已通過完整對抗閘門的。frontmatter 裡的 `depth` 欄位
同時編碼了提煉深度與「驗證它的閘門強度」。

---

## 持續治理（`/lint`）

> 📊 **Slide 13**

![Continuous Governance](docs/images/slide-continuous-governance.png)

pipeline 不是 ingest 完就結束。`/lint` 會持續健檢 wiki，把結構性問題浮出來：

- **Dead links**——指向已不存在頁面的 wikilink
- **Orphan pages**——沒有任何入連結的 wiki 頁
- **Stale raw items**——`raw/` 裡擱置超過 14 天未提煉的筆記
- **Contradictions**——跨頁面互相衝突的 claim
- **Governance candidates**——該合併／拆分／重構的頁面，歸檔進 `_governance/` 等待結構化辯論

`/lint governance` 會消化治理佇列：triage（分級）→ 結構化辯論（用同一套 5 角色管線）
→ 連結網路重寫。偵測與解決，在同一個 skill 裡閉環。

---

## 安裝

> 需要 Python 3.11+（設定載入器用到標準庫 `tomllib`）。

本專案是 tool-neutral 的：同時出貨 Claude 格式（`agents/claude/*.md`）與
Codex 格式（`agents/codex/*.toml`）的角色代理人。依你的 runtime 選一條安裝路徑：

**Claude Code（plugin）**

1. 用 `/plugin` 安裝（讀 `.claude-plugin/plugin.json`）。

**Codex 及其他 runtime（指向目錄）**

1. Clone 這個 repo。
2. 把你的 runtime 指向 repo 的 `skills/` 與 `agents/codex/`
   （Codex 沒有 Claude 那種 `/plugin` 市集安裝，用目錄掛載的方式接）。

**接著（兩種路徑共通）**

3. 把 `templates/vault/` 骨架複製到你的 vault 根目錄。
4. 複製並編輯設定：`.vault-meta.example.toml` → `.vault-meta.toml`，放在你的 vault 根目錄
   （見下方〈設定〉）。
5. 試跑：在 vault 根目錄對 `raw/` 裡的筆記執行 `/ingest`。

完整設定流程見 `templates/vault/ONBOARDING.md`。

## 設定

所有「每個部署不一樣」的值都集中在一個 tool-neutral 的 **`.vault-meta.toml`**
（Claude 與 Codex 透過 `lib/vault_meta.py` 讀同一個檔，無需 adapter）。
複製 `.example` 後編輯：

| 欄位 | 用途 |
|---|---|
| `user.display_name` | 你的名字（metadata） |
| `language.writeback_label` | 頁面／報告寫回時使用的語言 |
| `vault.marker` | 你的根 `CLAUDE.md` / `AGENTS.md` 帶的標題 |
| `vault.folders.*` | 你的 vault 資料夾名稱 |
| `critic.gate.cross_family_unavailable` | `downgrade`（預設）或 `block` |
| `tiers.default` | `fast` \| `medium` \| `deep`——預設提煉深度（可選） |

## 這個專案不包含什麼

說清楚範圍，免得誤會：

**本專案解決的是「提煉（compile）」這一段**——也就是 Compile-not-summarize 的引擎：
5 角色管線、跨家族 critic、Stage A／B 隔離。它讓「從原始素材萃取出可信知識頁」
這件事變得可靠。

**它不包含「從零搭一套 LLM Wiki 架構」**。「raw → wiki、ingest／query／lint」這套基本
骨架是 Karpathy 的 pattern、社群也已有許多實作；本專案不重造這一層，只附一個最小可跑的
範本 vault（`templates/vault/`）讓你接上。除此之外，你的個人主題分類（topic 詞彙）、
與特定部署環境的整合，都由你自己定義，不在本匯出範圍內。

## License

MIT——見 [LICENSE](LICENSE)。意思是：你可以自由使用、修改、散布（含商業用途），
唯一條件是保留版權聲明；作者不負擔保責任。
