# llm-wiki-governance

把你的筆記、對話與草稿，**編譯（compile）**成一份策展、互聯、且每次寫入都先通過
**跨家族 critic**（不同模型家族互相對抗審查）把關的知識 wiki。

這是 Andrej Karpathy [LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f)
概念的延伸——補上他未點出的一層：**把提煉當成編譯，而不是摘要**，並用治理（governance）
確保每一頁的品質。

> English version: [README.md](README.md)

![知識的提煉：編譯（Compile）而非摘要（Summarize）](docs/images/slide-compile-not-summarize.png)

[主要功能](#主要功能) · [結構](#llm-wiki-與知識庫結構) · [核心主張](#核心主張compile-not-summarize) · [運作機制](#運作機制) · [安裝](#安裝) · [指令](#指令) · [設定](#設定)

---

## 主要功能

- **Compile, not summarize** — 把來源當原始碼編譯，而非壓成有損摘要（這是本專案的核心主張）
- **5 角色萃取管線** — Question → Reader → Comparator → Distiller → Critic，強制分工拆解
- **跨家族對抗 critic** — 用不同模型家族互審，而非叫同一個模型批改自己作業
- **Stage A／B 絕對隔離** — 分析唯讀；只有通過閘門的 Stage B 才寫得進 wiki
- **內建 wiki page schema** — 我們定義好四型態的頁面定義、frontmatter、邊界與 completion hard gate（`wiki/instructions.md`），不是只給你空資料夾
- **萃取分級** — fast／medium／deep，依來源價值選擇成本上限
- **持續治理** — `/lint` 不只健檢（死連結、孤兒、矛盾），還做**治理**：合併／拆分／重構的結構化辯論

---

## LLM Wiki 與知識庫結構

Andrej Karpathy 提出 **LLM Wiki** 這個 pattern：與其每次查詢都用 RAG 重新推導答案，不如讓
LLM **持續維護一份 wiki**——新來源進來，就增量地建立並交叉連結頁面。

> *"Obsidian is the IDE; the LLM is the programmer; the wiki is the codebase."* — Karpathy

他的 gist **刻意停在概念層**——他明說那是一個 pattern、不是實作，資料夾結構、schema、頁面
格式都屬於實作細節、不在 gist 規定的範圍。**這些抽象決定，這個開源都替你做成了具體實作**：
下面的資料夾結構、頁面 schema 與格式，就是本專案對 Karpathy pattern 的一套可直接跑的具體化。

**Karpathy 原本定義的：**

- **三層**：`raw/`（不可變來源）→ wiki（LLM 生成的 markdown）→ schema（一份設定檔，如
  `CLAUDE.md`／`AGENTS.md`，教 LLM 怎麼維護 wiki）
- **三操作**：`ingest`（讀進新來源）／`query`（提問附引用）／`lint`（健檢）
- **兩個導覽檔**：`index.md`（內容目錄）、`log.md`（時間序日誌）
- **鬆散的頁面型態**：summary、entity、concept、comparison、overview、synthesis

**我們在上面新增／具體化的（這是本專案的重點）：**

| 我們加的 | 對 Karpathy 的關係 |
|---|---|
| 具體可跑的資料夾結構 + 範本 vault | Karpathy 刻意不規定結構；我們給一個能直接跑的 |
| `dialogs/`、`writings/` 兩個輸入來源 | Karpathy 只有 `raw/`；我們讓 **AI 對話**與**你自己的草稿**也是一級來源 |
| `/tidy` 指令 | Karpathy 沒有；在 ingest 前先 normalize frontmatter／tag |
| `/lint` 的**治理**（`/lint governance`）| Karpathy 的 lint 只健檢；我們加上合併／拆分／重構的結構化辯論 |
| **內建 wiki page schema** + 每型 hard gate | Karpathy 的頁面型態是鬆散建議；我們收斂成 4 型，附完整的頁面定義／frontmatter／邊界規格（`wiki/instructions.md`），並用 hard gate 強制——不是給你空資料夾 |
| `context/wiki-purpose.md` 範圍章程 | 每個 topic 的 Goal／Key Questions／Scope／Thesis；pipeline 讀它判斷 in／out of scope（類似 nashsu 的 `purpose.md`）|
| **compile 引擎**：Stage A／B 隔離、5 角色管線、跨家族 critic、tiers | Karpathy 沒有提煉品質機制；這是本專案的核心（詳見[運作機制](#運作機制)）|
| `_governance/`、`_proposals/`、`_campaigns/` 暫存區 | 支撐治理與多代理人流程的非 wiki 內容 |

下面是**本開源採用的知識庫（vault）結構**——你可以照搬。**資料夾名稱請維持下列預設值**：skills 與 hooks 目前都以這些名字運作（`.vault-meta.toml` 留有 `vault.folders.*` 欄位，但全面支援改名尚未完成，現階段請勿改名）。

![知識庫結構 Vault Topology](docs/images/slide-vault-topology.png)

```
your-vault/
├── context/            身分層（新增；永遠載入，pipeline 不寫）
│   ├── about-me.md         你是誰（角色、目標、風格）
│   ├── conventions.md      寫作與結構慣例（語言、命名、frontmatter）
│   ├── wiki-purpose.md     每個 topic 的範圍章程（Goal／Scope／Thesis）
│   └── instructions.md     context/ 的局部地圖
├── raw/                外部素材 — 文章、逐字稿、剪藏（沿用 Karpathy，不可變）
│   ├── example-source-note.md       範例：尚未 ingest
│   ├── example-already-ingested.md  範例：已 ingest
│   └── instructions.md              raw/ 局部地圖（不可變、ingested 流程）
├── dialogs/            AI 對話存檔（新增 — 對話也是一級來源）
│   └── instructions.md     dialogs/ 局部地圖
├── writings/           你自己的寫作、草稿、spec（新增 — 你的產出也是來源）
│   ├── fleeting/  specs/  articles/   三類產出
│   └── instructions.md     writings/ 局部地圖
├── wiki/               AI 策展的知識（沿用 Karpathy；只有 Stage B 寫得進來）
│   ├── sources/            「這個來源說了什麼」
│   ├── concepts/           「這個概念是什麼意思」
│   ├── entities/           「這個東西是什麼」（人、工具、組織）
│   ├── syntheses/          「我跨來源得到什麼結論」
│   ├── index.md            內容地圖（沿用 Karpathy）
│   ├── log.md              時間序稽核軌跡（沿用 Karpathy）
│   ├── tags.md             受控 tag 詞彙表
│   └── instructions.md     寫回語言與頁面型態規則（schema 的一部分）
├── _governance/        治理候選佇列（新增 — 待合併／拆分／重構的頁面）
├── _proposals/         （新增｜執行時產生）每次 run 的暫存提案 + STATUS，run 結束才刪
├── _campaigns/         （新增｜執行時產生）批次 campaign 的綁定裁決與分波計畫
├── .vault-meta.toml    每個 vault 一份的設定檔（schema；Claude／Codex 共用）
├── CLAUDE.md           Claude 的根入口（schema 設定檔）
├── AGENTS.md           Codex 的根入口（CLAUDE.md 的對應版本）
└── ONBOARDING.md       設定指南（複製範本後照它走一遍）
```

`wiki/` 的四個子資料夾——sources／concepts／entities／syntheses——**型態的名字**沿用 Karpathy
鬆散列出的詞彙；但**每一型「是什麼、必須包含什麼、不能變成什麼」的具體定義是我們的**——完整
明文寫在出貨的 `wiki/instructions.md`（這份規格就是把我們自用的 vault instructions 去個人化後開源
出來的，本身就是本專案的差異化之一）。四型各回答一個問題、各帶一道 completion hard gate：

- **sources/** — 「誰、何時、說了什麼」（一份 raw 來源的提煉；必須有錨定 claim 與證據等級）
- **concepts/** — 「這個抽象概念是什麼」（一個框架／原則；必須界定範圍邊界）
- **entities/** — 「這個具體東西是什麼」（人／組織／工具；無來源不得帶觀點）
- **syntheses/** — 「我跨來源下了什麼結論」（必須引用 2+ 來源）

hard gate 在結構層就擋掉「範疇錯誤」：source 頁不得帶無來源的結論、concept 頁不得宣稱
自己是某個特定人的觀點。

schema 層由三個檔擔當：根入口 `CLAUDE.md`／`AGENTS.md`（教 LLM 怎麼維護 wiki）、頁面規格
`wiki/instructions.md`（上面那套四型定義），以及範圍章程 **`context/wiki-purpose.md`**——每個 topic
的 Goal／Key Questions／Scope in·out／Thesis，pipeline 每次 run 都讀它判斷材料在不在範圍內（對應
nashsu 的 `purpose.md`，但只有策展人能改、pipeline 不自寫）。

一句話：Karpathy 給了 `raw → wiki → schema` 的概念骨架與 `ingest`／`query`／`lint`；本專案把它
**具體化成能跑的結構**，並補上 **compile 提煉品質**與**持續治理**這兩層 Karpathy 沒有的東西。

---

## 核心主張：Compile, not summarize

摘要是**有損壓縮**——抓住大意，卻丟掉結構、細節與推理鏈。同一份來源丟進摘要器跑兩次，
你得到的是「平均的平均」，這就是 AI 研究圈說的 **Degeneration of Thought**（Liang et al., 2023）。
多數 LLM wiki 實作正是如此：單次 LLM pass、沒有對抗審查、沒有忠實度檢查——產出**看起來**
很稱職，但那是**摘要，不是編譯**。

編譯不同，它是有結構的拆解，四個動作：

- **Parse 解析**——把來源拆成有型別、且錨定回原文的 claim
- **Differentiate 差異化**——對照既有知識，標出相同／不同／矛盾
- **Route 路由**——把材料導向正確的頁面型態，附精確執行計畫
- **Verify 對抗驗證**——用**不同模型家族**對照原文審查產出

這四步由下面的 5 角色管線執行（Reader=parse、Comparator=differentiate、Distiller=route、
Critic=verify，Question 是前置定錨）。產出會保留原文的論證結構、claim 仍可溯源、矛盾被
**標示出來而非被平均掉**。

---

## 運作機制

### 頁面 schema 與 hard gate（我們定義的）

![四大知識型態的認識論邊界 Epistemic Matrix](docs/images/slide-epistemic-matrix.png)

repo 直接出貨一份完整的頁面規格（`wiki/instructions.md`）：四個型態各自的**必備內容**、
**frontmatter schema**、**頁面邊界**（「不得變成什麼」）與 **completion 準則**。這些準則是 hard
gate：`depth: deep` 的頁面缺任一必備項，`lint` 會報 FAIL、提煉流程的 Critic 不放它寫回——
completion 由 Critic／Lint 依這份規格判定並報告，機械層另外驗授權 artifact 與 frontmatter。另有
一道機械偵測器（`lib/codename_detector.py`）擋住把 pipeline 流程用語（`G-*`、`Wave N` 等）寫進
wiki 正文，讓頁面只留知識、不留流程語言。這把 Karpathy 鬆散的頁面型態，變成一道**寫進去前
就守住的認識論邊界**。

### Stage A／Stage B 絕對隔離

![Stage A / Stage B](docs/images/slide-stage-ab-isolation.png)

設計不變式：**Stage A（分析）唯讀；只有受閘門的 Stage B 才寫入。** deep tier 的五個代理人在
`_proposals/` 底下產出提案、彼此辯論品質（fast 留在對話中、治理辯論在 `_governance/`）——分析
階段不碰 wiki。寫入只在兩種情況後發生：**supervised**（人逐項審查核准）或 **autonomous**（該 tier
的 critic 閘門通過，爭議項自動延後）。

這道隔離由幾層守住，**強度依 runtime 而定**：`lib/write_auth.py` 在 Stage B 進入時產生一份**短效
JSON 授權 manifest**（記錄被授權的目標檔 + TTL，預設 30 分），寫檔前驗證目標在不在授權清單；
搭配的 hooks 在支援硬攔截的 runtime（Claude PreToolUse）直接擋下未授權寫入，其他 runtime
（Codex `apply_patch`）則以事後 revert 作為 backstop。git 是最後防線。

### 5 角色萃取管線

![5 角色萃取管線 Extraction Pipeline](docs/images/slide-extraction-pipeline.png)

不是用一個 prompt 同時讀又寫，而是把萃取拆成五個各司其職、有嚴格交接合約的角色——它們
正是上面 compile 四步驟的執行者：

| 角色 | 做什麼 |
|---|---|
| **Question** | 拆解「這頁最終要回答什麼」（5W1H + Socratic + 充分性判定）——讀之前先定錨 |
| **Reader**（parse）| 產出錨定的 claim 清單，每條標證據型別並回指原文 |
| **Comparator**（differentiate）| 對照既有 wiki：相同／不同／新增／矛盾／邊界 |
| **Distiller**（route）| 路由材料（新頁／更新／合併／拆分／忽略）並起草，附執行計畫 |
| **Critic**（verify）| 對照 15 條 reject 條件對抗式審查，預設「這頁不該過」 |

### 跨家族對抗審查

![跨家族對抗審查 Cross-Family Critic](docs/images/slide-cross-family-critic.png)

多數「AI 審自己作業」是叫同一個模型批評自己。這套 pipeline 把審查交給**不同的模型家族**
——獨立性來自家族差異，而非對同一組權重重新下 prompt。deep tier：起草方（同家族 Critic）
先審 → 跨家族 Critic（`codex`／`gemini`／`claude` analyzer）獨立審同一份產出 → 仲裁者調和兩邊
裁決，鐵則是**絕不把致命發現平均掉**（從嚴者勝）。當沒有跨家族 critic 可用時，行為可設定
（`downgrade` 預設／`block` 從嚴）；autonomous deep 另有 `tiers.autonomous_deep.all_cross_family_unavailable`
（三家全不可用時降為 medium）。

### 萃取分級

![萃取分級 Extraction Tiers](docs/images/slide-extraction-tiers.png)

你可以選擇提煉深度（這是一個成本上限），預設為 `deep`：

| Tier | 管線 | Critic | 何時用 |
|---|---|---|---|
| **fast** | 單次 pass | 無 | 簡單筆記、低風險剪藏 |
| **medium** | 完整 5 角色 | 一個同家族 critic | 一般文章、中等複雜度 |
| **deep** | 完整 5 角色 | 跨家族 critic + 仲裁者 | 高價值來源、必須忠實 |

**單向棘輪**：tier 只能升不能降。frontmatter 的 `depth` 欄位同時編碼了提煉深度與「驗證它的
閘門強度」——`depth: shallow` 是待重新提煉的候選，`depth: deep` 則已通過完整對抗閘門。

### 持續治理

![持續治理 Continuous Governance](docs/images/slide-continuous-governance.png)

pipeline 不是 ingest 完就結束。`/lint` 持續健檢 wiki，把結構性問題浮出來：死連結、孤兒頁、
`raw/` 裡擱置超過 14 天未提煉的筆記、跨頁矛盾、該合併／拆分／重構的候選（歸檔進
`_governance/`）。`/lint governance` 消化治理佇列：triage → 結構化辯論（用同一套 5 角色管線）
→ 連結網路重寫。偵測與解決，在同一個 skill 裡閉環——這是 Karpathy 的 lint 沒有的治理層。

---

## 安裝

> 需要 Python 3.11+（設定載入器用到標準庫 `tomllib`）。

**先建立知識庫結構，再裝 pipeline**（write-gate hooks 選配）。plugin 只帶 skills／agents，**不含 wiki 結構**
——結構由 `templates/vault/` 提供。

### 第一步：建立你的知識庫結構

1. 把 `templates/vault/` 骨架複製到你想放知識庫的位置（Obsidian vault、純資料夾或 git repo 皆可）。
2. 複製設定檔：`.vault-meta.example.toml` → `.vault-meta.toml`，編輯 `user.display_name`、
   `language.writeback_label`、`vault.marker`。
3. **對齊 marker**：vault 根目錄的 `CLAUDE.md`（或 `AGENTS.md`）第一個標題，要等於設定裡的
   `vault.marker`（skill 的 preflight 會檢查，不符就 abort）。
4. 在 `wiki/instructions.md` 的 Active topics 定義你的主題詞彙。

> 已經有 Karpathy 式 vault 的人，只要補上設定檔、`dialogs／writings／_governance` 資料夾與
> marker，不必重建。

### 第二步：安裝 pipeline

本專案是 tool-neutral 的：同時出貨 Claude（`agents/claude/*.md`）與 Codex（`agents/codex/*.toml`）
格式的角色代理人。挑一條適合你 runtime 的路徑。

**Claude Code — 從 marketplace 安裝（推薦）**

把這兩行貼進 Claude Code：

```
/plugin marketplace add <owner>/llm-wiki-governance
/plugin install llm-wiki-governance@llm-wiki-governance
```

第一行**註冊**這個 repo 當 plugin marketplace（讀 `.claude-plugin/marketplace.json`），第二行才
真正**安裝**。裝完後 skills（`ingest`／`query`／`lint`／`tidy`）與 8 個 role agent 會自動載入。把
`<owner>` 換成這個 repo 的 GitHub 路徑（`owner/repo`）。

> 裝成 plugin 後，指令會帶 plugin 命名空間，例如 **`/llm-wiki-governance:ingest`**。

**Claude Code — 本機掛載（測試／不發佈）**

clone 後直接掛：

```
claude --plugin-dir /path/to/llm-wiki-governance
```

或把 `skills/*` 複製到 `~/.claude/skills/`、`agents/claude/*` 複製到 `~/.claude/agents/`——這種
裝法指令是**裸的** `/ingest`、`/query`…（無命名空間）。

**Codex 及其他 runtime**

clone 這個 repo，把你的 runtime 指向 `skills/` 與 `agents/codex/`（Codex 沒有 Claude 那種
`/plugin` 市集，用目錄掛載的方式接）。

### 第三步：安裝 write-gate hooks（建議）

跑 `hooks/install.sh <你的-vault-路徑>`：它會把 git **pre-commit** hook 裝進 vault，並**印出** PreToolUse／PostToolUse／SessionStart／Stop 的設定讓你貼進 runtime 設定檔（Claude `settings.json`／Codex `config.toml`）。**沒有 hooks，Stage A／B 隔離
與寫入授權只停在 agent 規約層**；裝了 hooks 才有機械強制（Claude 硬擋未授權寫入；Codex 事後
revert + 提交前 backstop）。細節見 `hooks/README.md`。

### 第四步：試跑

在 vault 根目錄對 `raw/` 裡的範例筆記執行 `/ingest`，再 `/query` 問它一點東西。完整設定流程見
`templates/vault/ONBOARDING.md`。

---

## 指令

典型流程：把素材丟進 `raw/` → `/ingest` 編譯成 wiki 頁 → `/query` 提問 → 定期 `/lint` 健檢。
全部從 **vault 根目錄**執行。

| 你輸入 | pipeline 做什麼 |
|---|---|
| `/ingest` | 把一篇 `raw/`／`dialogs/`／`writings/` 來源編譯成 wiki 頁（預設 deep：5 角色 + 跨家族 critic）|
| `/ingest fast` | 單次淺編譯，適合簡單、低風險的筆記 |
| `/query <問題>` | 讀 wiki 回答並附引用；要存成新頁時先給 triage 建議，**經你核准**才走 `query-crystallize` 寫入 |
| `/lint` | 健檢 wiki：死連結、孤兒、矛盾、過期 raw、缺漏概念 |
| `/lint governance` | 消化治理佇列：分級 → 結構化辯論 → 連結網路重寫 |
| `/tidy` | 在 ingest 前整理筆記：normalize frontmatter、tag 詞彙與 body 格式（taxonomy 變更採提案制、會 append `log.md`）|

> 提煉深度（fast／medium／deep）與單篇／批次／campaign，是在 `/ingest` 啟動時選擇，不是獨立
> 指令。裝成 plugin 時，指令前面要加命名空間（`/llm-wiki-governance:ingest`）。

---

## 設定

所有「每個部署不一樣」的值都集中在一個 tool-neutral 的 **`.vault-meta.toml`**（Claude 與 Codex
透過 `lib/vault_meta.py` 讀同一個檔，無需 adapter）。複製 `.example` 後編輯：

| 欄位 | 用途 |
|---|---|
| `user.display_name` | 你的名字（metadata）|
| `language.writeback_label` | 頁面／報告寫回時使用的語言 |
| `vault.marker` | 你的根 `CLAUDE.md`／`AGENTS.md` 帶的標題 |
| `vault.folders.*` | vault 資料夾名稱（**保留欄位**；目前固定為預設名，請勿改名）|
| `tiers.default` | `fast`｜`medium`｜`deep`——預設提煉深度 |
| `review_mode.default` | `supervised`（人逐項核准）｜`autonomous`（critic 閘門）|
| `critic.gate.cross_family_unavailable` | `downgrade`（預設）或 `block` |
| `critic.gate.cross_families` | 用來做跨家族交叉檢查的模型家族清單（如 `["codex", "gemini"]`）|
| `tiers.autonomous_deep.all_cross_family_unavailable` | autonomous deep 時三家 critic 全不可用的處置（如 `downgrade_to_medium`）|

**Critic 姿態**：多數人不會裝齊三個 analyzer CLI，所以預設 `downgrade`（缺跨家族 critic 就
降一級 tier）。要強制跨家族審查才寫入，設 `block`。

**Canonical 模式（選用）**：在 `.vault-meta.toml` 旁放一個空的 `.llm-wiki-managed` 檔，設定缺失
／無效時會 **fail loud** 而不是默默套用預設值。

---

## 這個專案不包含什麼

- **不重造 LLM Wiki 的基本骨架**。「raw → wiki、ingest／query／lint」是 Karpathy 的 pattern、
  社群也已有許多實作；本專案不重做這層，只附一個最小可跑的範本 vault（`templates/vault/`）
  讓你接上。
- **不含你的個人主題分類**（topic 詞彙）與特定部署環境的整合——這些由你自己定義。

---

## License

MIT——見 [LICENSE](LICENSE)。意思是：你可以自由使用、修改、散布（含商業用途），唯一條件
是保留版權聲明；作者不負擔保責任。
