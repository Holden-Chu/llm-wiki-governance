#!/usr/bin/env python3
"""Tests for cross_critic.py. Stdlib only; run: python3 test_cross_critic.py

Fake `codex`, `claude` and `agy` executables go first on PATH, so the real code path runs (argv, stdin,
process groups, kill-guard, chunking, retries, report) without calling any model. Each fake
appends a JSON record of its argv, stdin, cwd and pids to $STUB_LOG/calls.jsonl and behaves per
$STUB_MODE. Run it under every interpreter the adapters may resolve (homebrew python3 and the
macOS system /usr/bin/python3, which lacks os.waitid).
"""
import json, os, re, shutil, signal, subprocess, sys, tempfile, time
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "cross_critic.py")
PY = sys.executable
MARKER = "<<<CROSS_CRITIC_SURFACE>>>"

STUB = r'''#!@PY@
import json, os, signal, subprocess, sys, time
log = os.environ["STUB_LOG"]
mode = os.environ.get("STUB_MODE", "ok")
counter = os.path.join(log, "count")
n = (int(open(counter).read()) if os.path.exists(counter) else 0) + 1
open(counter, "w").write(str(n))
stdin = sys.stdin.buffer.read().decode("utf-8")  # strict: every payload must be valid UTF-8
rec = dict(name=os.path.basename(sys.argv[0]), argv=sys.argv[1:], stdin=stdin, cwd=os.getcwd(),
           pid=os.getpid(), pgid=os.getpgid(0), n=n)

def save(**extra):
    rec.update(extra)
    with open(os.path.join(log, "calls.jsonl"), "a") as fh:
        fh.write(json.dumps(rec) + "\n")

def answer(text):
    sys.stdout.write("stdout: " + text + "\n")
    if "-o" in sys.argv:  # emulate codex's --output-last-message
        with open(sys.argv[sys.argv.index("-o") + 1], "w") as fh:
            fh.write(text + "\n")

if mode == "hang":
    save(); time.sleep(3600)
elif mode == "stubborn":  # ignores SIGTERM, and so does the child it leaves behind
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(3600)"])
    save(child=child.pid); time.sleep(3600)
elif mode == "fail" or (mode == "fail_second" and n >= 2):
    save(); sys.stderr.write("ERROR: 400 model not supported\n"); sys.exit(1)
elif mode == "empty" or (mode == "empty_then_ok" and n == 1):
    save(); sys.exit(0)
elif mode == "slow_empty":
    save(); time.sleep(3); sys.exit(0)
elif mode == "fail_stdout":
    save(); sys.stdout.write("Failed to authenticate\n"); sys.exit(1)
elif mode == "nomatch":
    save(); answer("no verdict keyword here")
elif mode == "partial":
    save(); sys.stdout.write("half a review\n")
    sys.stderr.write("[agy] print timeout after 5m0s with turn in progress; returning partial output\n")
elif mode == "stdout_only":
    save(); sys.stdout.write("critic_verdict: pass (stdout)\n")
else:
    save(); answer("critic_verdict: pass (%d chars)" % len(stdin or sys.argv[2]))
'''

ROOT = tempfile.mkdtemp(prefix="cc-test-")  # every artifact, the runner's run_dirs included; removed at exit
STUBS = tempfile.mkdtemp(prefix="stubs-", dir=ROOT)
for _name in ("codex", "claude", "agy"):
    _path = os.path.join(STUBS, _name)
    with open(_path, "w") as _fh:
        _fh.write(STUB.replace("@PY@", PY))
    os.chmod(_path, 0o755)
GIT_DIR = tempfile.mkdtemp(prefix="git-", dir=ROOT)
subprocess.run(["git", "init", "-q", GIT_DIR], check=True)
PLAIN_DIR = tempfile.mkdtemp(prefix="plain-", dir=ROOT)

cases = []
def check(name, cond): cases.append((name, bool(cond)))


def load(log):
    path = os.path.join(log, "calls.jsonl")
    if not os.path.exists(path):
        return []
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def setup(prompt, mode, path):
    tmp = tempfile.mkdtemp(prefix="run-", dir=ROOT)
    log = os.path.join(tmp, "log")
    os.mkdir(log)
    pfile = os.path.join(tmp, "prompt.txt")
    if isinstance(prompt, bytes):
        with open(pfile, "wb") as fh:
            fh.write(prompt)
    else:
        with open(pfile, "w", encoding="utf-8", newline="") as fh:
            fh.write(prompt)
    env = dict(os.environ, STUB_MODE=mode, STUB_LOG=log, TMPDIR=ROOT,
               PATH=path if path is not None else STUBS + os.pathsep + os.environ.get("PATH", ""))
    return pfile, log, env


def run(family, prompt, *extra, mode="ok", path=None, cd=PLAIN_DIR, pfile=None):
    made, log, env = setup(prompt, mode, path)
    argv = [PY, SCRIPT, family, pfile or made, "--cd", cd] + list(extra)
    t0 = time.monotonic()
    p = subprocess.run(argv, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                       timeout=90)
    return SimpleNamespace(code=p.returncode, out=p.stdout, err=p.stderr, calls=load(log),
                           secs=time.monotonic() - t0)


PROV = re.compile(r"^\*\*Provenance:\*\* (.+)$", re.M)
def prov(out):
    m = PROV.search(out)
    return dict(kv.split("=", 1) for kv in m.group(1).split(" · ")) if m else {}


def gone(pid, wait=3.0):
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        time.sleep(0.1)
    return False


FORBIDDEN = {"--dangerously-bypass-approvals-and-sandbox", "--dangerously-skip-permissions",
             "--full-auto", "--yolo", "workspace-write", "danger-full-access"}
PROMPT = "Review this. Return critic_verdict.\n"
argvs = []

# ① codex: fixed read-only argv, payload on stdin, own process group, verdict from -o
r = run("codex", PROMPT, cd=GIT_DIR)
a = r.calls[0]["argv"] if r.calls else []
argvs.append(a)
p = prov(r.out)
check("① codex ok: exit 0", r.code == 0)
check("① codex ok: provenance family/form/status/verdict/attempts",
      (p.get("family"), p.get("command_form"), p.get("exit_status"), p.get("verdict_provenance"),
       p.get("attempts")) == ("codex", "stdin-file", "0", "codex", "1"))
check("① codex argv: exec --ephemeral -s read-only -C <dir>",
      a[:6] == ["exec", "--ephemeral", "-s", "read-only", "-C", GIT_DIR])
check("① codex argv: prompt read from stdin ('-' last), -o last-message file",
      a[-1:] == ["-"] and "-o" in a)
check("① codex argv: git dir → no --skip-git-repo-check", "--skip-git-repo-check" not in a)
check("① codex: stdin carries the prompt byte for byte", r.calls and r.calls[0]["stdin"] == PROMPT)
check("① codex: cwd is --cd",
      r.calls and os.path.realpath(r.calls[0]["cwd"]) == os.path.realpath(GIT_DIR))
check("① codex: runs in its own process group", r.calls and r.calls[0]["pgid"] == r.calls[0]["pid"])
check("① codex: verdict text taken from the -o file",
      "critic_verdict: pass" in r.out and "stdout: critic_verdict" not in r.out)

r = run("codex", PROMPT, cd=PLAIN_DIR)
check("② codex argv: non-git dir → --skip-git-repo-check",
      r.calls and "--skip-git-repo-check" in r.calls[0]["argv"])
r = run("codex", PROMPT, mode="stdout_only")
check("② codex: falls back to stdout when -o stays empty",
      r.code == 0 and "critic_verdict: pass (stdout)" in r.out)

# ③ gemini: canonical agy argv, prompt embedded, stdin closed
r = run("gemini", PROMPT)
a = r.calls[0]["argv"] if r.calls else []
argvs.append(a)
p = prov(r.out)
check("③ gemini ok: exit 0, positional, verdict_provenance=gemini",
      r.code == 0 and p.get("command_form") == "positional" and p.get("verdict_provenance") == "gemini")
check("③ gemini argv: canonical order with the prompt embedded",
      a[:7] == ["--print", PROMPT, "--sandbox", "--print-timeout", "0s", "--disable-slash-commands",
                "--settings"] and len(a) == 8)
settings = json.loads(a[7]) if len(a) == 8 else {}
deny = settings.get("permissions", {}).get("deny", [])
check("③ gemini argv: auto mode off, only read_file allowed",
      settings.get("agentMode") == "" and settings["permissions"]["allow"] == ["read_file(*)"])
check("③ gemini argv: deny rules cover every writing, running and network action",
      {"write_file(*)", "command(*)", "read_url(*)", "execute_url(*)", "download_url(*)",
       "mcp(*)"} <= set(deny))
check("③ gemini: stdin is /dev/null", r.calls and r.calls[0]["stdin"] == "")
check("③ gemini: output relayed", "stdout: critic_verdict: pass" in r.out)

# ③b claude: read tools only, customizations off, payload on stdin
r = run("claude", PROMPT)
a = r.calls[0]["argv"] if r.calls else []
argvs.append(a)
p = prov(r.out)
check("③b claude ok: exit 0, stdin-file, verdict_provenance=claude",
      r.code == 0 and p.get("command_form") == "stdin-file" and p.get("verdict_provenance") == "claude")
check("③b claude argv: only Read, Glob and Grep are exposed",
      "--tools" in a and a[a.index("--tools") + 1] == "Read,Glob,Grep")
check("③b claude argv: safe mode, no MCP, no session, dontAsk",
      {"--safe-mode", "--strict-mcp-config", "--no-session-persistence"} <= set(a)
      and "--permission-mode" in a and a[a.index("--permission-mode") + 1] == "dontAsk")
check("③b claude: stdin carries the prompt byte for byte", r.calls and r.calls[0]["stdin"] == PROMPT)
r = run("claude", PROMPT, mode="fail_stdout")
check("③b claude auth error on stdout: UNAVAILABLE and shown in the report",
      r.code == 3 and len(r.calls) == 1 and "Failed to authenticate" in r.out)

# ④ --model passthrough; no write-capable or permission-skipping flag ever appears
r1 = run("codex", PROMPT, "--model", "m-test")
r2 = run("gemini", PROMPT, "--model", "m-test")
a1 = r1.calls[0]["argv"] if r1.calls else []
a2 = r2.calls[0]["argv"] if r2.calls else []
argvs += [a1, a2]
check("④ codex --model → -m", "-m" in a1 and a1[a1.index("-m") + 1] == "m-test")
check("④ gemini --model → --model", a2[-2:] == ["--model", "m-test"])
r3 = run("claude", PROMPT, "--model", "m-test")
a3 = r3.calls[0]["argv"] if r3.calls else []
argvs.append(a3)
check("④ claude --model → --model", a3[-2:] == ["--model", "m-test"])
check("④ no forbidden flag in any argv", all(not (set(x) & FORBIDDEN) for x in argvs))

# ⑤ kill-guard: hang → timeout, no retry, process gone
for fam in ("codex", "claude", "gemini"):
    r = run(fam, PROMPT, "--timeout", "2", mode="hang")
    p = prov(r.out)
    check(f"⑤ {fam} hang: UNAVAILABLE, exit 3", r.code == 3 and r.out.startswith("UNAVAILABLE"))
    check(f"⑤ {fam} hang: reason=timeout, verdict_provenance=none, one attempt",
          p.get("reason") == "timeout" and p.get("verdict_provenance") == "none"
          and p.get("attempts") == "1" and len(r.calls) == 1)
    check(f"⑤ {fam} hang: returns within timeout + grace", r.secs < 2 + 5 + 3)
    check(f"⑤ {fam} hang: analyzer process gone", r.calls and gone(r.calls[0]["pid"]))

r = run("codex", PROMPT, "--timeout", "2", mode="stubborn")
check("⑥ SIGTERM-ignoring hang: exit 3, reason=timeout",
      r.code == 3 and prov(r.out).get("reason") == "timeout")
check("⑥ SIGTERM-ignoring hang: leader and its child both killed (no orphan)",
      r.calls and gone(r.calls[0]["pid"]) and gone(r.calls[0]["child"]))

# ⑦ retries: empty/unmatched output → exactly one retry; non-zero exit → none
r = run("codex", PROMPT, mode="empty")
check("⑦ empty output: retried once, then UNAVAILABLE unparseable",
      r.code == 3 and len(r.calls) == 2 and prov(r.out).get("reason") == "unparseable")
r = run("gemini", PROMPT, mode="empty_then_ok")
check("⑦ empty then ok: verdict on the retry, attempts=2",
      r.code == 0 and prov(r.out).get("attempts") == "2" and "Retried once" in r.out)
r = run("codex", PROMPT, "--expect", "critic_verdict", mode="nomatch")
check("⑦ --expect unmatched: retried once, then UNAVAILABLE", r.code == 3 and len(r.calls) == 2)
r = run("codex", PROMPT, "--expect", r"^critic_verdict: (pass|reject)")
check("⑦ --expect matched: verdict", r.code == 0)
r = run("gemini", PROMPT, mode="fail")
check("⑦ non-zero exit: no retry, reason=exit_nonzero",
      r.code == 3 and len(r.calls) == 1 and prov(r.out).get("reason") == "exit_nonzero")
check("⑦ non-zero exit: stderr tail in the report", "ERROR: 400 model not supported" in r.out)
r = run("gemini", PROMPT, mode="partial")
check("⑦ agy partial output (exit 0 + 'print timeout'): timeout, no retry, output withheld",
      r.code == 3 and len(r.calls) == 1 and prov(r.out).get("reason") == "timeout"
      and "half a review" not in r.out)
r = run("codex", PROMPT, "--timeout", "7", mode="slow_empty")
check("⑦ budget left < 5 s: the retry is not started, reason=timeout",
      r.code == 3 and len(r.calls) == 1 and prov(r.out).get("reason") == "timeout"
      and "budget ran out" in r.out)
for fam in ("codex", "claude", "gemini"):
    r = run(fam, PROMPT, path="/usr/bin:/bin")
    p = prov(r.out)
    check(f"⑦ {fam} missing CLI: UNAVAILABLE not_found, exit_status=127",
          r.code == 3 and p.get("reason") == "not_found" and p.get("exit_status") == "127")

# ⑧ chunking: instructions repeated, UTF-8 safe, exact overlap, exact reassembly
INSTR = "You are reviewing material for Claude. Return critic_verdict.\n"
MATERIAL = "".join(f"line {i:04d}: " + "€→√∑" * (i % 7) + " ascii tail\n" for i in range(900))
BIG = INSTR + MARKER + "\n" + MATERIAL
r = run("codex", BIG, "--cap", "20000", "--chunk", "15000")
payloads = [c["stdin"] for c in r.calls]
n = len(payloads)
p = prov(r.out)
bodies = [x.split("]\n\n", 1)[1] for x in payloads]
check("⑧ chunked: exit 0, several calls, command_form=chunked, chunks=N",
      r.code == 0 and n > 1 and p.get("command_form") == "chunked" and p.get("chunks") == str(n))
check("⑧ chunked: every call within --chunk bytes", all(len(x.encode()) <= 15000 for x in payloads))
check("⑧ chunked: every call starts with the instructions", all(x.startswith(INSTR) for x in payloads))
check("⑧ chunked: marker never sent", all(MARKER not in x for x in payloads))
check("⑧ chunked: banners numbered part i of N",
      all(f"part {i} of {n} " in x for i, x in enumerate(payloads, 1)))
check("⑧ chunked: 500-char overlap between consecutive parts",
      all(bodies[k][:500] == bodies[k - 1][-500:] for k in range(1, n)))
check("⑧ chunked: material reassembles exactly", bodies[0] + "".join(b[500:] for b in bodies[1:]) == MATERIAL)
check("⑧ chunked: parts end on a newline", all(b.endswith("\n") for b in bodies))
check("⑧ chunked: report carries every part", all(f"part {i}/{n}" in r.out for i in range(1, n + 1)))
r = run("gemini", BIG, "--cap", "20000", "--chunk", "15000")
check("⑧ chunked gemini: payload in argv, every call within --chunk bytes",
      r.code == 0 and len(r.calls) > 1 and all(len(c["argv"][1].encode()) <= 15000 for c in r.calls))
r = run("codex", BIG, "--cap", "20000", "--chunk", "15000", mode="fail_second")
check("⑧ chunk failure: UNAVAILABLE at part 2, earlier part not passed off as a verdict",
      r.code == 3 and len(r.calls) == 2 and "part 2/" in r.out and "not a verdict on their own" in r.out)
r = run("codex", INSTR + MARKER + "\n" + "short material\n")
check("⑧ marker under cap: one call, marker line dropped",
      r.code == 0 and len(r.calls) == 1 and r.calls[0]["stdin"] == INSTR + "short material\n")

# ⑨ usage errors: exit 2 and nothing is run
usage = [
    ("over cap without marker", ("x" * 30000 + "\n", "--cap", "20000", "--chunk", "15000")),
    ("marker twice", (INSTR + MARKER + "\n" + "a\n" + MARKER + "\nb\n",)),
    ("--chunk above --cap", (PROMPT, "--chunk", "200000")),
    ("instructions leave no room per part",
     ("i" * 14000 + "\n" + MARKER + "\n" + MATERIAL, "--cap", "20000", "--chunk", "15000")),
    ("invalid --expect regex", (PROMPT, "--expect", "(")),
    ("prompt not UTF-8", (b"\xff\xfe broken\n",)),
    ("empty prompt", ("   \n",)),
]
for label, (prompt, *extra) in usage:
    r = run("codex", prompt, *extra)
    check(f"⑨ usage error ({label}): exit 2, no call", r.code == 2 and not r.calls)
r = run("codex", PROMPT, pfile="/nonexistent/prompt.txt")
check("⑨ usage error (missing prompt file): exit 2", r.code == 2 and not r.calls)
r = run("codex", PROMPT, cd="/nonexistent/dir")
check("⑨ usage error (--cd not a directory): exit 2", r.code == 2 and not r.calls)
r = run("codex", "x" * 30000 + "\n", "--cap", "20000", "--chunk", "15000")
check("⑨ over-cap error names the marker line", MARKER in r.err)

# ⑩ the parent's stdin is never handed to codex: an open, never-closed pipe must not hang it
pfile, log, env = setup(PROMPT, "ok", None)
with tempfile.TemporaryFile("w+") as out:
    proc = subprocess.Popen([PY, SCRIPT, "codex", pfile, "--cd", PLAIN_DIR], env=env,
                            stdin=subprocess.PIPE, stdout=out, stderr=subprocess.DEVNULL)
    try:
        code = proc.wait(timeout=20)
    except subprocess.TimeoutExpired:
        proc.kill()
        code = None
    proc.stdin.close()
check("⑩ parent stdin left open: codex still gets EOF, no hang", code == 0)

# ⑪ the script itself terminated (harness timeout): the analyzer group dies with it
pfile, log, env = setup(PROMPT, "hang", None)
proc = subprocess.Popen([PY, SCRIPT, "gemini", pfile, "--cd", PLAIN_DIR], env=env,
                        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                        text=True)
deadline = time.monotonic() + 10
while time.monotonic() < deadline and not load(log):
    time.sleep(0.1)
proc.send_signal(signal.SIGTERM)
out, _ = proc.communicate(timeout=20)
calls = load(log)
check("⑪ SIGTERM to the script: exit 3 with a terminated notice",
      proc.returncode == 3 and "terminated by signal" in out)
check("⑪ SIGTERM to the script: analyzer process gone", calls and gone(calls[0]["pid"]))

# ⑫ no writable temp directory (an outer sandbox): UNAVAILABLE, not a traceback
pfile, log, env = setup(PROMPT, "ok", None)
patched = ("import sys, tempfile; sys.path.insert(0, %r); import cross_critic\n"
           "def deny(**_): raise FileNotFoundError(2, 'No usable temporary directory')\n"
           "tempfile.mkdtemp = deny\nsys.exit(cross_critic.main(['gemini', %r]))" % (HERE, pfile))
r = subprocess.run([PY, "-B", "-c", patched], env=env, capture_output=True, text=True, timeout=30)
check("⑫ blocked temp dir: exit 3, reason=blocked, nothing run",
      r.returncode == 3 and prov(r.stdout).get("reason") == "blocked" and not load(log))

shutil.rmtree(ROOT, ignore_errors=True)

fail = [n for n, ok in cases if not ok]
for n, ok in cases:
    print(("PASS " if ok else "FAIL ") + n)
print()
if fail:
    print(f"{len(fail)}/{len(cases)} FAILED")
    sys.exit(1)
print(f"ALL {len(cases)} PASSED")
