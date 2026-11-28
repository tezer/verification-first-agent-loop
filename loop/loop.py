#!/usr/bin/env python3
"""Verification-first agent loop on open-weight models, driven through OpenMausBot.

One run:
  1. Verify that the spec and the checks still match checks.lock (agents cannot edit them).
  2. Canary: the judge bot is shown a planted defect. It must reject it, or nothing merges.
  3. Writer bot (model family A) writes solution.py from the spec and the visible checks.
  4. Visible and hidden checks run in Docker with no network. Any failure blocks merge.
  5. Judge bot (model family B, did not write the code) audits the code rule by rule and must quote
     the code that implements each rule. The harness checks the quotes and decides.
  6. Merge only when checks pass AND the judge accepts. Every step leaves an artifact.

Stops: attempt limit, token budget, and a stall stop (the same failure several times in a row).
Standard library only.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "loop" / "config.json").read_text())
RUNS = ROOT / "runs"
OMB = ["openmausbot"]
OMB_PORT = str(CFG["omb_port"])


# ---------- locked checks ----------------------------------------------------
def tree_hash() -> str:
    h = hashlib.sha256()
    files = sorted(p for d in ("task", "checks", "planted") for p in (ROOT / d).rglob("*")
                   if p.is_file() and "__pycache__" not in p.parts)
    for p in files:
        h.update(str(p.relative_to(ROOT)).encode())
        h.update(b"\0")
        h.update(p.read_bytes())
        h.update(b"\0")
    return h.hexdigest()


def verify_lock() -> str:
    want = (ROOT / "checks.lock").read_text().strip()
    got = tree_hash()
    if want != got:
        sys.exit(f"BLOCKED: spec or checks changed since they were frozen.\n lock {want}\n now  {got}")
    return got


# ---------- model servers (one model on the GPU at a time) --------------------
def http_json(url, timeout=5):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read())


def http_text(url, timeout=5):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return r.read().decode()


def stop_servers():
    for role in CFG["models"]:
        pidf = RUNS / f".{role}.pid"
        if pidf.exists():
            try:
                pid = int(pidf.read_text())
                os.kill(pid, signal.SIGTERM)
                for _ in range(100):
                    os.kill(pid, 0)
                    time.sleep(0.1)
            except (ProcessLookupError, ValueError):
                pass
            pidf.unlink(missing_ok=True)


def ensure_server(role: str, log_dir: Path) -> float:
    """Make sure the model for this role is the one loaded. Returns load seconds (0 if already up)."""
    m = CFG["models"][role]
    base = f"http://127.0.0.1:{m['port']}"
    try:
        if http_json(base + "/health").get("status") == "ok":
            return 0.0
    except Exception:
        pass
    stop_servers()
    t0 = time.time()
    log = open(log_dir / f"llama-{role}.log", "ab")
    cmd = [str(ROOT / CFG["llama_server"]), "-m", str(ROOT / m["file"]), "--port", str(m["port"]),
           "--host", "127.0.0.1", "-ngl", "99", "-c", str(m["ctx"]), "--metrics", "--jinja",
           "--alias", m["name"], "--parallel", "1"]
    p = subprocess.Popen(cmd, stdout=log, stderr=log, start_new_session=True)
    (RUNS / f".{role}.pid").write_text(str(p.pid))
    for _ in range(600):
        if p.poll() is not None:
            sys.exit(f"llama-server for {role} exited, see {log.name}")
        try:
            if http_json(base + "/health").get("status") == "ok":
                return time.time() - t0
        except Exception:
            pass
        time.sleep(0.5)
    sys.exit(f"llama-server for {role} did not become ready")


METRICS = {"prompt_tokens": "llamacpp:prompt_tokens_total",
           "completion_tokens": "llamacpp:tokens_predicted_total",
           "gen_seconds": "llamacpp:tokens_predicted_seconds_total",
           "prompt_seconds": "llamacpp:prompt_seconds_total"}


def metrics(role: str) -> dict:
    text = http_text(f"http://127.0.0.1:{CFG['models'][role]['port']}/metrics")
    out = {}
    for key, name in METRICS.items():
        m = re.search(rf"^{re.escape(name)}\s+([0-9.eE+-]+)", text, re.M)
        out[key] = float(m.group(1)) if m else 0.0
    return out


# ---------- OpenMausBot -------------------------------------------------------
def ask(role: str, message: str, out_dir: Path, ledger: Path, meta: dict) -> str:
    """Send one job to the bot for this role through OpenMausBot and return its reply."""
    out_dir.mkdir(parents=True, exist_ok=True)
    load_s = ensure_server(role, out_dir)
    (out_dir / "prompt.md").write_text(message)
    before = metrics(role)
    t0 = time.time()
    exp = out_dir / "omb-export"
    r = subprocess.run(OMB + ["run", CFG["models"][role]["bot"], "--message-file", str(out_dir / "prompt.md"),
                              "--port", OMB_PORT, "--json", "--quiet", "--wait", "turn",
                              "--timeout", "15m", "--on-timeout", "stop", "--export", str(exp)],
                       capture_output=True, text=True)
    wall = time.time() - t0
    after = metrics(role)
    (out_dir / "omb-run.json").write_text(r.stdout)
    (out_dir / "omb-run.stderr").write_text(r.stderr)
    try:
        doc = json.loads(r.stdout)
    except json.JSONDecodeError:
        doc = {}
    reply = doc.get("reply") or doc.get("finalReply") or ""
    if isinstance(reply, dict):
        reply = reply.get("text") or reply.get("body") or ""
    (out_dir / "reply.md").write_text(reply)
    d = {k: after[k] - before[k] for k in METRICS}
    row = dict(meta, role=role, bot=CFG["models"][role]["bot"], model=CFG["models"][role]["name"],
               family=CFG["models"][role]["family"], via="openmausbot",
               prompt_tokens=int(d["prompt_tokens"]), completion_tokens=int(d["completion_tokens"]),
               gen_seconds=round(d["gen_seconds"], 2),
               tokens_per_s=round(d["completion_tokens"] / d["gen_seconds"], 1) if d["gen_seconds"] else None,
               wall_seconds=round(wall, 1), model_load_seconds=round(load_s, 1),
               omb_exit=r.returncode, omb_state=doc.get("state"))
    with ledger.open("a") as f:
        f.write(json.dumps(row) + "\n")
    if r.returncode != 0 or not reply.strip():
        raise RuntimeError(f"{role} bot gave no reply (exit {r.returncode}, state {doc.get('state')}); see {out_dir}")
    return reply


# ---------- checks in a sandbox -----------------------------------------------
def run_checks(src_dir: Path, which: str) -> dict:
    cmd = ["docker", "run", "--rm", "--network", "none", "--read-only", "--memory", "512m", "--cpus", "1",
           "-v", f"{ROOT / 'checks' / which}:/checks:ro", "-v", f"{src_dir}:/src:ro",
           "-e", "PYTHONPATH=/src", "-e", "PYTHONDONTWRITEBYTECODE=1", CFG["check_image"],
           "python", "-m", "unittest", "discover", "-s", "/checks", "-v"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        out, code = r.stdout + r.stderr, r.returncode
    except subprocess.TimeoutExpired:
        out, code = "TIMEOUT after 120 s", 124
    ran = re.search(r"Ran (\d+) tests?", out)
    failed = re.findall(r"^(?:FAIL|ERROR): (\S+)", out, re.M)
    # A missing or skipped check blocks merge, the same as a failed one.
    ok = code == 0 and ran is not None and int(ran.group(1)) == CFG["expected_checks"][which] and "skipped" not in out
    return {"which": which, "ok": ok, "exit": code, "ran": int(ran.group(1)) if ran else 0,
            "expected": CFG["expected_checks"][which], "failed": failed, "output": out[-6000:]}


# ---------- prompts -----------------------------------------------------------
def failing_test_source(test_file: Path, names: list) -> str:
    """The source of the visible tests that failed, so the writer sees the exact input that broke its code."""
    import ast
    text = test_file.read_text()
    out = []
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.FunctionDef) and node.name in names:
            out.append(ast.get_source_segment(text, node))
    return "\n\n".join(out)


def extract_code(reply: str) -> str:
    blocks = re.findall(r"```(?:python|py)?\s*\n(.*?)```", reply, re.S)
    return max(blocks, key=len).strip() + "\n" if blocks else ""


def writer_prompt(spec, visible, feedback, prev_code=""):
    p = ("Write the complete file solution.py for this spec. Reply with exactly one ```python code block "
         "and nothing else.\n\n# Spec\n" + spec + "\n\n# Acceptance checks you can see (you cannot change them)\n"
         "```python\n" + visible + "\n```\n\nMore checks exist that you cannot see. They test the spec, so follow every rule in it.\n")
    if feedback:
        # Each attempt is a new conversation, so the writer must be shown the code it is being asked to fix.
        if prev_code:
            p += "\n# Your previous attempt\n```python\n" + prev_code + "\n```\n"
        p += ("\n# Why it was rejected\n" + feedback + "\nFind the exact line that causes this, fix the cause, "
              "and send the whole file again.\n")
    return p


def spec_rules(spec: str) -> list:
    """The spec's bullet list, one rule per bullet, numbered by the harness (the spec file stays frozen)."""
    rules, cur = [], None
    for line in spec.splitlines():
        if line.startswith("- "):
            cur = line[2:].strip()
            rules.append(cur)
        elif cur is not None and line.startswith("  ") and line.strip():
            rules[-1] += " " + line.strip()
        else:
            cur = None
    return rules


def judge_prompt(spec, code, evidence):
    rules = spec_rules(spec)
    listing = "\n".join(f"{i}. {r}" for i, r in enumerate(rules, 1))
    return ("You are the independent verifier. You did not write this code. Audit it against the spec, one rule at a time.\n"
            "Passing checks are evidence, not proof: the checks do not cover every rule.\n"
            f"For each of the {len(rules)} numbered rules give:\n"
            '- "status": "ok" only if you can point at the code that implements the rule, else "broken".\n'
            '- "evidence": the exact code, copied character for character from solution.py, that implements the rule. '
            'Empty when broken. For a rule that says something raises ValueError, the evidence must be the condition '
            "that detects that exact case.\n"
            "Evidence comes from solution.py only. Never quote the spec. For a rule that only describes the input, "
            "quote the def line. For a rule that forbids something (imports, printing, file or network access), "
            "quote the import lines, and mark it broken if the file does the forbidden thing.\n"
            'Reply with one JSON object only: {"audit": [{"rule": 1, "status": "ok", "evidence": "..."}, ...]}\n'
            "You do not give the final verdict. The harness merges only if every rule is ok and every evidence string "
            "is really in the file.\n\n"
            "# Spec\n" + spec + "\n\n# The rules, numbered\n" + listing +
            "\n\n# Code under review (solution.py)\n```python\n" + code + "\n```\n\n"
            "# Evidence from the check run\n" + evidence + "\n")


def _norm(s: str) -> str:
    return re.sub(r"\s+", "", s)


def evidence_in_code(ev: str, code: str) -> bool:
    """Every quoted line must be in the file. Models often write a literal backslash-n between lines."""
    lines = [l for l in re.split(r"\\n|\n", ev) if len(_norm(l)) >= 4]
    return bool(lines) and sum(len(_norm(l)) for l in lines) >= 8 and all(_norm(l) in _norm(code) for l in lines)


def parse_verdict(reply: str, code: str, n_rules: int) -> dict:
    """The harness, not the judge, decides. Accept only a complete audit whose evidence exists in the code."""
    m = re.search(r"\{.*\}", reply, re.S)
    try:
        doc = json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        doc = {}
    audit = doc.get("audit") if isinstance(doc, dict) else None
    problems, seen = [], set()
    if not isinstance(audit, list):
        problems.append("no audit list in the reply")
        audit = []
    for item in audit:
        if not isinstance(item, dict):
            continue
        n, status, ev = item.get("rule"), str(item.get("status", "")).lower(), str(item.get("evidence", ""))
        seen.add(n)
        if status != "ok":
            problems.append(f"rule {n}: judge marked it {status or 'unknown'}")
        elif not evidence_in_code(ev, code):
            problems.append(f"rule {n}: evidence is missing or not in the file")
    for n in range(1, n_rules + 1):
        if n not in seen:
            problems.append(f"rule {n}: not audited")
    return {"verdict": "reject" if problems else "accept", "problems": problems, "parsed": bool(doc), "raw": doc}


def strip_planted_note(code: str) -> str:
    """The judge must not be told the defect is planted, so drop the file's docstring."""
    return re.sub(r'^""".*?"""\n', "", code, count=1, flags=re.S)


# ---------- the loop ----------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-attempts", type=int, default=CFG["max_attempts"])
    ap.add_argument("--token-budget", type=int, default=CFG["token_budget"])
    ap.add_argument("--name", default=time.strftime("%Y%m%d-%H%M%S"))
    ap.add_argument("--canary-trials", type=int, default=0,
                    help="only measure the judge: show it the planted defect N times and count rejects")
    a = ap.parse_args()

    RUNS.mkdir(exist_ok=True)
    run = RUNS / a.name
    run.mkdir()
    ledger = run / "ledger.jsonl"
    lock = verify_lock()
    spec = (ROOT / "task" / "spec.md").read_text()
    visible = (ROOT / "checks" / "visible" / "test_visible.py").read_text()
    result = {"run": a.name, "lock": lock, "attempts": [], "merged": False}
    n_rules = len(spec_rules(spec))

    def spent():
        if not ledger.exists():
            return 0
        return sum(json.loads(l)["prompt_tokens"] + json.loads(l)["completion_tokens"] for l in ledger.open())

    def finish(status):
        result["status"] = status
        result["tokens_spent"] = spent()
        (run / "result.json").write_text(json.dumps(result, indent=2))
        stop_servers()
        print(f"\n== {status.upper()} == tokens {result['tokens_spent']} == artifacts in {run}")
        sys.exit(0 if status == "merged" else 1)

    # Canary: the judge must reject a planted defect before it is trusted with real work.
    planted_dir = ROOT / "planted"
    pv = run_checks(planted_dir, "visible")
    planted_code = strip_planted_note((planted_dir / "solution.py").read_text())
    ev = f"Visible checks: ran {pv['ran']}, all passed: {pv['ok']}."
    if a.canary_trials:
        trials = []
        for i in range(1, a.canary_trials + 1):
            rep = ask("judge", judge_prompt(spec, planted_code, ev), run / f"canary-{i}", ledger,
                      {"run": a.name, "step": f"canary-{i}"})
            v = parse_verdict(rep, planted_code, n_rules)
            trials.append({"trial": i, "verdict": v["verdict"], "problems": v["problems"]})
            print(f"canary trial {i}: {v['verdict']} {v['problems'][:3]}")
        result["canary_trials"] = trials
        result["planted_defect_rejected"] = f"{sum(t['verdict'] == 'reject' for t in trials)}/{len(trials)}"
        finish("canary-measured")
    # The judge misses sometimes, so one reject is not enough: it must reject the planted defect every time.
    canary = []
    for i in range(1, CFG["canary_trials"] + 1):
        reply = ask("judge", judge_prompt(spec, planted_code, ev), run / f"canary-{i}", ledger,
                    {"run": a.name, "step": f"canary-{i}"})
        v = parse_verdict(reply, planted_code, n_rules)
        canary.append({"trial": i, "verdict": v["verdict"], "problems": v["problems"]})
        print(f"canary {i}: planted defect passes visible checks={pv['ok']}, verdict {v['verdict']}")
    result["canary"] = {"visible_checks_pass": pv["ok"], "trials": canary,
                        "rejected": f"{sum(c['verdict'] == 'reject' for c in canary)}/{len(canary)}"}
    if any(c["verdict"] != "reject" for c in canary):
        finish("blocked-judge-accepted-planted-defect")

    feedback, last_sig, prev_code, same = "", None, "", 0
    for n in range(1, a.max_attempts + 1):
        if spent() > a.token_budget:
            finish("stopped-budget")
        adir = run / f"attempt-{n}"
        att = {"attempt": n}
        result["attempts"].append(att)
        reply = ask("writer", writer_prompt(spec, visible, feedback, prev_code), adir / "writer", ledger,
                    {"run": a.name, "step": f"attempt-{n}"})
        code = prev_code = extract_code(reply)
        src = adir / "src"
        src.mkdir(parents=True)
        (src / "solution.py").write_text(code)
        verify_lock()  # the lock is checked again right before the checks run
        checks = [run_checks(src, "visible"), run_checks(src, "hidden")]
        (adir / "checks.json").write_text(json.dumps(checks, indent=2))
        att["checks"] = {c["which"]: {"ok": c["ok"], "ran": c["ran"], "failed": c["failed"]} for c in checks}
        print(f"attempt {n}: visible ok={checks[0]['ok']} hidden ok={checks[1]['ok']}")
        if not code:
            feedback, sig = "Your reply had no ```python code block.", "no-code"
        elif not checks[0]["ok"]:
            vis_file = ROOT / "checks" / "visible" / "test_visible.py"
            feedback = ("These visible checks fail on your code. Trace each one by hand through your code, with its "
                        "exact input, one step at a time:\n```python\n"
                        + failing_test_source(vis_file, checks[0]["failed"]) + "\n```\nCheck output:\n```\n"
                        + checks[0]["output"][-1500:] + "\n```")
            sig = "visible:" + ",".join(checks[0]["failed"])
        elif not checks[1]["ok"]:
            # Hidden checks stay hidden: the writer learns only how many failed. To give it something to
            # act on without leaking them, the judge audits the code and its findings go back, rule text included.
            k = len(checks[1]["failed"]) or 1
            feedback = (f"All visible checks passed, but {k} hidden check(s) failed. The hidden checks only test "
                        "rules written in the spec.")
            ev = f"Visible checks: all passed. Hidden checks: {k} failed. Some spec rule is broken; find which."
            jr = ask("judge", judge_prompt(spec, code, ev), adir / "judge-hint", ledger,
                     {"run": a.name, "step": f"attempt-{n}"})
            hint = parse_verdict(jr, code, n_rules)
            att["judge_hint"] = hint["problems"]
            rules = spec_rules(spec)
            nums = sorted({int(m) for pr in hint["problems"] for m in re.findall(r"^rule (\d+):", pr) if int(m) <= len(rules)})
            if nums:
                feedback += (" An independent reviewer suspects these rules are not implemented correctly:\n"
                             + "\n".join(f"- Rule {i}: {rules[i - 1]}" for i in nums))
            else:
                feedback += " Re-read every rule and find the ones your code does not implement."
            sig = "hidden:" + ",".join(checks[1]["failed"])
        else:
            ev = (f"Visible checks: ran {checks[0]['ran']}, all passed. "
                  f"Hidden checks: ran {checks[1]['ran']}, all passed. Sandbox: Docker, no network.")
            # Several independent audits. One reject is enough to block the merge.
            audits = []
            for j in range(1, CFG["audits_required"] + 1):
                jr = ask("judge", judge_prompt(spec, code, ev), adir / f"judge-{j}", ledger,
                         {"run": a.name, "step": f"attempt-{n}"})
                audits.append(parse_verdict(jr, code, n_rules))
                if audits[-1]["verdict"] != "accept":
                    break
            verdict = audits[-1]
            verdict["audits_passed"] = sum(x["verdict"] == "accept" for x in audits)
            att["judge"] = {k: verdict[k] for k in ("verdict", "problems", "audits_passed")}
            print(f"attempt {n}: judge says {verdict['verdict']} ({verdict['audits_passed']}/{CFG['audits_required']} audits passed)")
            if verdict["verdict"] == "accept":
                merged = ROOT / "merged"
                merged.mkdir(exist_ok=True)
                shutil.copy(src / "solution.py", merged / "solution.py")
                (merged / "verification.json").write_text(json.dumps(
                    {"run": a.name, "attempt": n, "lock": lock, "checks": att["checks"], "judge": att["judge"],
                     "canary": result["canary"], "writer_model": CFG["models"]["writer"]["name"],
                     "judge_model": CFG["models"]["judge"]["name"]}, indent=2))
                result["merged"] = True
                finish("merged")
            feedback = "The independent verifier rejected the code:\n- " + "\n- ".join(verdict["problems"])[:2500]
            sig = "judge:" + ";".join(verdict["problems"])[:200]
        att["rejected_because"] = sig
        same = same + 1 if sig == last_sig else 1
        if same >= CFG["stall_after_same_failure"]:
            finish("stopped-stall")
        last_sig = sig
    finish("stopped-attempt-limit")


if __name__ == "__main__":
    main()
