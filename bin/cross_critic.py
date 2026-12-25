#!/usr/bin/env python3
"""cross_critic.py — run one cross-family CLI analyzer (codex, claude, or gemini via agy).

The single implementation of the CLI-analyzer router contract in
${CLAUDE_PLUGIN_ROOT}/pipeline/distillation-pipeline.md §7. The codex-, claude- and gemini-analyzer adapters
write a prompt file, call this script, and relay its report verbatim. The router used to live in
adapter prose; prose-level router steps were weak insurance, this makes them mechanical.

What it owns (adapters must not re-implement any of it):
  command shape  fixed read-only argv per family; callers choose only --cd and --model
  read-only      enforced by flags, never by the prompt: codex by its OS sandbox; agy by leaving
                 auto mode and by deny rules (AGY_READ_ONLY); claude by exposing only Read, Glob and Grep. agy's --sandbox
                 covers shell commands only: headless agy defaults to "auto" mode, and agy 1.6.4 with
                 --sandbox alone writes files into the reviewed directory.
                 live_readonly_check.py re-tests this against the real CLIs.
  stdin          codex and claude read the payload file on stdin (content plus EOF); agy gets
                 /dev/null
  kill-guard     every call runs in its own process group and is killed (group SIGTERM, then
                 SIGKILL) when the run's --timeout budget runs out. A Perl `alarm` signals only
                 the direct child, and codex's node launcher does not forward SIGALRM to its
                 native binary, which is left running.
  chunking       over --cap bytes, the review material below the marker line is split into calls
                 of at most --chunk bytes that each repeat the instructions above it
  retry          timeout, non-zero exit, missing binary: 0 retries; exit 0 with empty output or
                 output not matching --expect: 1 retry
  provenance     family, command_form, exit_status, verdict_provenance, plus reason, attempts,
                 chunks, elapsed and run_dir (raw logs of every call)

It never switches family and never analyzes anything itself. A failed family prints UNAVAILABLE
and exits 3; the caller picks the next family (§7).

agy's own --print-timeout is switched off (0s), so --timeout is the only time limit. If agy still
reports a print timeout on stderr, that is classified as a timeout, never as a verdict.

Prompt file: UTF-8. When the material may exceed --cap, write the instructions, then a line
holding only <<<CROSS_CRITIC_SURFACE>>>, then the review material. The marker line is dropped
before sending. A prompt over --cap without the marker is refused (exit 2): splitting it blindly
would leave every part after the first without instructions.

The default --timeout (570 s for the whole run) keeps a run inside the Claude Code Bash tool's
600 s ceiling, so this script, not the harness, reports the timeout.

CLI:
  cross_critic.py {codex,claude,gemini} PROMPT_FILE [--cd DIR] [--expect REGEX] [--model MODEL]
                  [--timeout SEC] [--cap BYTES] [--chunk BYTES] [--overlap CHARS]
Exit: 0 verdict · 2 usage error · 3 UNAVAILABLE
Tests: python3 test_cross_critic.py (fake CLIs on PATH; no model calls)
"""
import argparse
import bisect
import json
import os
import re
import shlex
import signal
import subprocess
import sys
import tempfile
import time

MARKER = "<<<CROSS_CRITIC_SURFACE>>>"
DEFAULT_TIMEOUT = 570    # s for the whole run; codex startup alone has exceeded 120 s
DEFAULT_CAP = 120_000    # bytes in one call; agy has returned complete output for a ~123 KB prompt
DEFAULT_CHUNK = 100_000  # bytes per call once the prompt is over the cap
DEFAULT_OVERLAP = 500    # characters of the previous part repeated at the start of the next
KILL_GRACE = 5           # s between the group SIGTERM and SIGKILL
MIN_CALL = 5             # s; with less budget left, a call is not started
AGY_PRINT_TIMEOUT = "0s"  # no limit of its own; the kill-guard owns the budget
# Two layers. Outside auto mode, headless agy refuses every action that is not allowed here, so a
# tool added by a later agy version is refused too, but such a refusal ends the turn. The deny
# rules (they beat allow, and subagents inherit them) let the model carry on after a refusal.
# With command denied agy cannot list or search directories, so prompts must name exact files.
AGY_READ_ONLY = json.dumps({"agentMode": "", "toolPermission": "request-review", "permissions": {
    "allow": ["read_file(*)"],
    "deny": ["write_file(*)", "command(*)", "read_url(*)", "execute_url(*)", "download_url(*)",
             "mcp(*)"]}})
CLI = {"codex": "codex", "claude": "claude", "gemini": "agy"}
AGY_PARTIAL = re.compile(r"print timeout", re.IGNORECASE)
TAIL_LINES = 20
EXIT_OK, EXIT_USAGE, EXIT_UNAVAILABLE = 0, 2, 3

_running = {"proc": None}  # the call in flight, for the termination handler


class UsageError(Exception):
    """Bad arguments or an unusable prompt file (exit 2)."""


# ---- prompt → payloads -------------------------------------------------------------------

def read_prompt(path):
    try:
        with open(path, encoding="utf-8", newline="") as fh:
            text = fh.read()
    except UnicodeDecodeError as exc:
        raise UsageError(f"prompt file is not valid UTF-8: {path} ({exc.reason} at byte {exc.start})")
    except OSError as exc:
        raise UsageError(f"cannot read prompt file {path}: {exc.strerror}")
    if not text.strip():
        raise UsageError(f"prompt file is empty: {path}")
    if "\x00" in text:
        raise UsageError(f"prompt file contains a NUL byte: {path}")
    return text


def split_marker(text):
    """(instructions, material) around the marker line; (None, text) when there is none."""
    lines = text.splitlines(keepends=True)
    hits = [i for i, line in enumerate(lines) if line.strip() == MARKER]
    if not hits:
        return None, text
    if len(hits) > 1:
        raise UsageError(f"{MARKER} appears on {len(hits)} lines; use it exactly once")
    return "".join(lines[:hits[0]]), "".join(lines[hits[0] + 1:])


def nbytes(text):
    return len(text.encode("utf-8"))


def banner(i, n, overlap):
    note = (f"[cross_critic: part {i} of {n} of the review material; each part is reviewed in a "
            "separate call under the same instructions.")
    if i > 1:
        note += f" Its first {overlap} characters repeat the end of part {i - 1}."
    return note + (" Judge only what is shown; do not report material as missing because it is "
                   "in another part.]\n\n")


def plan_spans(material, budget, overlap):
    """Character spans of at most `budget` UTF-8 bytes, cut after a newline when one falls in the
    second half of the span; each span starts `overlap` characters before the previous end."""
    cum = [0]
    for ch in material:
        o = ord(ch)
        cum.append(cum[-1] + (1 if o < 0x80 else 2 if o < 0x800 else 3 if o < 0x10000 else 4))
    spans, start = [], 0
    while True:
        end = bisect.bisect_right(cum, cum[start] + budget) - 1
        if end >= len(material):
            spans.append((start, len(material)))
            return spans
        cut = material.rfind("\n", start, end)
        if cut != -1 and cum[cut + 1] - cum[start] >= budget // 2:
            end = cut + 1
        spans.append((start, end))
        start = max(end - overlap, start + 1)


def build_payloads(text, cap, chunk, overlap):
    instructions, material = split_marker(text)
    whole = text if instructions is None else instructions + material
    if nbytes(whole) <= cap:
        return [whole]
    if instructions is None:
        raise UsageError(
            f"prompt is {nbytes(whole)} bytes, over the {cap}-byte cap, and has no {MARKER} line; "
            "put the instructions above that line and the review material below it, so every "
            "part keeps the instructions")
    budget = chunk - nbytes(instructions) - nbytes(banner(9999, 9999, overlap))
    if budget <= 8 * overlap:  # a part must stay longer than the overlap, even at 4 bytes/char
        raise UsageError(
            f"the instructions above {MARKER} leave {max(budget, 0)} bytes of review material per "
            f"part (more than {8 * overlap} needed); shorten them or raise --chunk")
    spans = plan_spans(material, budget, overlap)
    return [instructions + banner(i, len(spans), overlap) + material[s:e]
            for i, (s, e) in enumerate(spans, 1)]


# ---- one call ----------------------------------------------------------------------------

def in_git_worktree(path):
    try:
        out = subprocess.run(["git", "-C", path, "rev-parse", "--is-inside-work-tree"],
                             stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return out.returncode == 0 and out.stdout.strip() == "true"


def command(family, payload, payload_path, workdir, model, last_path, git_ok):
    """(argv, stdin_path, display) for one call. The read-only flags are fixed on purpose."""
    if family == "codex":
        argv = ["codex", "exec", "--ephemeral", "-s", "read-only", "-C", workdir]
        if not git_ok:
            argv.append("--skip-git-repo-check")
        if model:
            argv += ["-m", model]
        argv += ["-o", last_path, "-"]
        return argv, payload_path, f"{shlex.join(argv)} < {shlex.quote(payload_path)}"
    if family == "claude":
        # --safe-mode: no CLAUDE.md, hooks, plugins or MCP servers, so the review is not steered
        # by the user's own instructions. dontAsk denies anything that would need a prompt.
        argv = ["claude", "-p", "--safe-mode", "--strict-mcp-config", "--no-session-persistence",
                "--permission-mode", "dontAsk", "--output-format", "text",
                "--tools", "Read,Glob,Grep"]
        if model:
            argv += ["--model", model]
        return argv, payload_path, f"{shlex.join(argv)} < {shlex.quote(payload_path)}"
    argv = ["agy", "--print", payload, "--sandbox", "--print-timeout", AGY_PRINT_TIMEOUT,
            "--disable-slash-commands", "--settings", AGY_READ_ONLY]
    if model:
        argv += ["--model", model]
    return argv, None, f'agy --print "$(cat {shlex.quote(payload_path)})" {shlex.join(argv[3:])}'


def leader_exited(proc):
    """Has the group leader exited? Checked without reaping it: an unreaped leader keeps its PID,
    and so the process-group ID, from being reused before the SIGKILL."""
    if not hasattr(os, "waitid"):  # macOS system Python 3.9: wait out the grace period
        return False
    try:
        return os.waitid(os.P_PID, proc.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is not None
    except ChildProcessError:
        return True


def signal_group(pgid, sig):
    """False once nothing in the group can be signalled. macOS answers EPERM, not ESRCH, when
    the only member left is the unreaped leader."""
    try:
        os.killpg(pgid, sig)
        return True
    except (ProcessLookupError, PermissionError):
        return False


def stop_group(proc, grace):
    """Group SIGTERM, up to `grace` s for the leader to exit, then group SIGKILL. Never reaps,
    so it is safe inside the termination handler."""
    if signal_group(proc.pid, signal.SIGTERM):
        deadline = time.monotonic() + grace
        while time.monotonic() < deadline and not leader_exited(proc):
            time.sleep(0.1)
        signal_group(proc.pid, signal.SIGKILL)  # stragglers, such as a launcher's native child


def kill_group(proc, grace=KILL_GRACE):
    stop_group(proc, grace)
    proc.wait()


def run_call(argv, stdin_path, workdir, timeout, stem):
    rec = {"status": None, "timed_out": False, "error": None, "limit": timeout,
           "stdout_path": stem + ".stdout", "stderr_path": stem + ".stderr"}
    start = time.monotonic()
    with open(rec["stdout_path"], "wb") as out, open(rec["stderr_path"], "wb") as err, \
            open(stdin_path or os.devnull, "rb") as inp:
        try:
            proc = subprocess.Popen(argv, stdin=inp, stdout=out, stderr=err, cwd=workdir,
                                    start_new_session=True)
        except OSError as exc:
            rec["error"] = exc
            rec["status"] = 127 if isinstance(exc, FileNotFoundError) else 126
        else:
            _running["proc"] = proc
            try:
                rec["status"] = proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                rec["timed_out"] = True
                kill_group(proc)
                rec["status"] = proc.returncode
            finally:
                _running["proc"] = None
    rec["elapsed"] = time.monotonic() - start
    return rec


def read_text(path):
    try:
        with open(path, encoding="utf-8", errors="replace", newline="") as fh:
            return fh.read()
    except OSError:
        return ""


def classify(family, rec, expect):
    if rec["error"] is not None:
        return "not_found" if isinstance(rec["error"], FileNotFoundError) else "exec_error"
    if rec["timed_out"]:
        return "timeout"
    if family == "gemini" and AGY_PARTIAL.search(rec["stderr"]):
        return "timeout"  # agy hit its own --print-timeout: exit 0 with partial output
    if rec["status"] != 0:
        return "exit_nonzero"
    if not rec["text"].strip() or (expect and not expect.search(rec["text"])):
        return "unparseable"
    return "ok"


# ---- report ------------------------------------------------------------------------------

def provenance(family, form, status, verdict, reason, calls, n, run_dir):
    elapsed = round(sum(c["elapsed"] for c in calls))
    return "**Provenance:** " + " · ".join((
        f"family={family}", f"command_form={form}", f"exit_status={status}",
        f"verdict_provenance={verdict}", f"reason={reason}", f"attempts={len(calls)}",
        f"chunks={n}", f"elapsed={elapsed}s", f"run_dir={run_dir}"))


def explain(family, c):
    reason = c["reason"]
    if reason == "not_found":
        return f"`{CLI[family]}` is not on PATH"
    if reason == "exec_error":
        return f"could not start the CLI: {c['error']}"
    if reason == "timeout" and c.get("skipped"):
        return "the --timeout budget ran out before this call could start"
    if reason == "timeout" and c["timed_out"]:
        return f"killed after {c['limit']:.0f}s (process group SIGTERM, then SIGKILL)"
    if reason == "timeout":
        return "agy stopped at its own --print-timeout and returned partial output"
    if reason == "exit_nonzero":
        return "the CLI exited non-zero (auth, quota, model, or sandbox error; see the output tails)"
    if reason == "unparseable":
        return "exit 0, but the output was empty or did not match --expect"
    return "ok"


def report_verdict(family, form, n, calls, outputs, run_dir):
    lines = []
    if n == 1:
        lines += ["**Cross-critic command:**", f"`{outputs[0]['display']}`", ""]
    else:
        lines += ["**Cross-critic commands (one per part):**"]
        lines += [f"- part {r['part']}/{n}: `{r['display']}`" for r in outputs]
        lines += [""]
    lines += [provenance(family, form, 0, family, "ok", calls, n, run_dir), ""]
    retried = sorted({c["part"] for c in calls if c["attempt"] == 2})
    if retried:
        lines += [f"Retried once (first output empty or unmatched): part "
                  f"{', '.join(map(str, retried))}.", ""]
    if n == 1:
        lines += ["**CLI output:**", outputs[0]["text"].rstrip("\n")]
    else:
        lines += [f"The review material was split into {n} parts, each reviewed in a separate call "
                  "under the same instructions. A reject or blocking finding in any part stands "
                  "for the whole review.", ""]
        for r in outputs:
            lines += [f"**CLI output — part {r['part']}/{n}:**", r["text"].rstrip("\n"), ""]
    print("\n".join(lines).rstrip("\n"))


def report_unavailable(family, form, n, calls, run_dir):
    bad = calls[-1]
    status = "none" if bad.get("skipped") else bad["status"]
    lines = [f"UNAVAILABLE — {family} produced no verdict. Do not substitute your own analysis; "
             "the caller chooses the next family (§7).", "",
             provenance(family, form, status, "none", bad["reason"], calls, n, run_dir), "",
             "**Attempts:**"]
    for c in calls:
        lines.append(f"- part {c['part']}/{n} · attempt {c['attempt']} · reason={c['reason']} · "
                     f"exit_status={'none' if c.get('skipped') else c['status']} · "
                     f"{c['elapsed']:.0f}s — {explain(family, c)}")
        if c.get("skipped"):
            continue
        lines.append(f"  command: `{c['display']}`")
        size = os.path.getsize(c["stdout_path"]) if os.path.exists(c["stdout_path"]) else 0
        lines.append(f"  stdout: {size} bytes, not a verdict ({c['stdout_path']})")
        streams = [("stderr", c["stderr"])]
        if c["reason"] == "exit_nonzero":  # claude reports auth and quota errors on stdout
            streams.append(("stdout", c["text"]))
        for name, text in streams:
            tail = text.rstrip("\n").splitlines()[-TAIL_LINES:]
            if tail:
                lines.append(f"  {name}, last {len(tail)} lines:")
                lines += ["      " + t for t in tail]
    if n > 1 and any(c["reason"] == "ok" for c in calls):
        lines += ["", "Parts reviewed before the failure are not a verdict on their own; their logs "
                      "are in run_dir."]
    print("\n".join(lines))


# ---- main --------------------------------------------------------------------------------

def _terminated(signum, _frame):
    # No proc.wait() here: the interrupted frame may hold Popen's waitpid lock.
    for other in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(other, signal.SIG_IGN)
    proc = _running["proc"]
    if proc is not None:
        stop_group(proc, grace=1)
    print(f"UNAVAILABLE — cross_critic was terminated by signal {signum}; the analyzer's process "
          "group was killed. No verdict.")
    sys.exit(EXIT_UNAVAILABLE)


def run(args):
    if args.chunk > args.cap:
        raise UsageError(f"--chunk ({args.chunk}) must not exceed --cap ({args.cap})")
    try:
        expect = re.compile(args.expect, re.MULTILINE) if args.expect else None
    except re.error as exc:
        raise UsageError(f"--expect is not a valid regex: {exc}")
    workdir = os.path.abspath(os.path.expanduser(args.cd or os.getcwd()))
    if not os.path.isdir(workdir):
        raise UsageError(f"--cd is not a directory: {workdir}")
    payloads = build_payloads(read_prompt(args.prompt_file), args.cap, args.chunk, args.overlap)

    family, n = args.family, len(payloads)
    form = "chunked" if n > 1 else ("positional" if family == "gemini" else "stdin-file")
    try:
        run_dir = tempfile.mkdtemp(prefix="cross_critic-")
    except OSError as exc:
        print(f"UNAVAILABLE — {family} was not started: no writable temp directory ({exc}). An outer "
              "sandbox is blocking this runner; run the same command with escalated permissions. "
              "No verdict.\n\n" + provenance(family, form, "none", "none", "blocked", [], n, "none"))
        return EXIT_UNAVAILABLE
    git_ok = family == "codex" and in_git_worktree(workdir)
    deadline = time.monotonic() + args.timeout
    calls, outputs = [], []
    for i, payload in enumerate(payloads, 1):
        payload_path = os.path.join(run_dir, f"part-{i}.payload.txt")
        with open(payload_path, "w", encoding="utf-8", newline="") as fh:
            fh.write(payload)
        for attempt in (1, 2):
            stem = os.path.join(run_dir, f"part-{i}.attempt-{attempt}")
            argv, stdin_path, display = command(family, payload, payload_path, workdir,
                                                args.model, stem + ".last.txt", git_ok)
            remaining = deadline - time.monotonic()
            if calls and remaining < MIN_CALL:  # the first call always gets the whole budget
                rec = {"part": i, "attempt": attempt, "reason": "timeout", "skipped": True,
                       "timed_out": False, "status": None, "elapsed": 0.0}
                calls.append(rec)
                break
            rec = run_call(argv, stdin_path, workdir, remaining, stem)
            rec.update(part=i, attempt=attempt, display=display,
                       stderr=read_text(rec["stderr_path"]))
            last = read_text(stem + ".last.txt") if family == "codex" else ""
            rec["text"] = last if last.strip() else read_text(rec["stdout_path"])
            rec["reason"] = classify(family, rec, expect)
            calls.append(rec)
            if rec["reason"] != "unparseable":
                break
        if rec["reason"] != "ok":
            report_unavailable(family, form, n, calls, run_dir)
            return EXIT_UNAVAILABLE
        outputs.append(rec)
    report_verdict(family, form, n, calls, outputs, run_dir)
    return EXIT_OK


def _count(minimum):
    def parse(value):
        number = int(value)
        if number < minimum:
            raise argparse.ArgumentTypeError(f"must be >= {minimum}")
        return number
    return parse


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="cross_critic.py",
        description="Run one cross-family CLI analyzer deterministically (see the module docstring).")
    parser.add_argument("family", choices=sorted(CLI))
    parser.add_argument("prompt_file")
    parser.add_argument("--cd", help="working root for the analyzer (default: current directory)")
    parser.add_argument("--expect", help="regex the output must match to count as a verdict "
                                         "(default: any non-empty output)")
    parser.add_argument("--model", help="model override; only when the caller asked for one")
    parser.add_argument("--timeout", type=_count(1), default=DEFAULT_TIMEOUT,
                        help=f"seconds for the whole run, every call included (default {DEFAULT_TIMEOUT})")
    parser.add_argument("--cap", type=_count(1), default=DEFAULT_CAP,
                        help=f"largest single call in bytes (default {DEFAULT_CAP})")
    parser.add_argument("--chunk", type=_count(1), default=DEFAULT_CHUNK,
                        help=f"bytes per call once over the cap (default {DEFAULT_CHUNK})")
    parser.add_argument("--overlap", type=_count(0), default=DEFAULT_OVERLAP,
                        help=f"characters repeated between parts (default {DEFAULT_OVERLAP})")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    for signum in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(signum, _terminated)
    try:
        return run(args)
    except UsageError as exc:
        print(f"cross_critic: usage error: {exc}", file=sys.stderr)
        return EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main())
