#!/usr/bin/env python3
"""Tests of the progress command (headless/.local/bin/progress). usage: test_progress.py [<progress>]; prints each mismatch, exit 1 on any."""
import json, os, subprocess, sys, tempfile
DOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
CMD = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(DOT, "headless", ".local", "bin", "progress")
CONF = os.path.join(DOT, "headless", ".claude", "journal", "journal.json")
bad = checks = 0


def check(name, got, want):
    global bad, checks
    checks += 1
    if got != want:
        bad += 1
        print(f"FAIL {name}\n  got  {got!r}\n  want {want!r}")


with tempfile.TemporaryDirectory() as tmp:
    json.dump({**json.load(open(CONF)), "runs": tmp + "/runs"}, open(tmp + "/journal.json", "w"))
    work = tmp + "/work"
    os.makedirs(work)
    base = {"run": "demo", "dir": work, "steps": [
        {"name": "file", "check": "cat out.txt", "expect": "^ready$"},
        {"name": "liar", "check": "echo RESULT FAIL", "expect": "RESULT PASS"},
        {"name": "exits", "check": "echo RESULT PASS; exit 3", "expect": "RESULT PASS"},
        {"name": "hangs", "check": "echo RESULT PASS; sleep 5", "expect": "RESULT PASS", "seconds": 0.2},
        {"name": "empty", "check": "echo ok", "expect": "ok"}]}

    def run(*a):
        r = subprocess.run([sys.executable, CMD, *a], capture_output=True, text=True, env={**os.environ, "JOURNAL_CONFIG": tmp + "/journal.json", "CLAUDE_CODE_SESSION_ID": "s1"})
        return r.returncode, ((r.stdout + r.stderr).strip().splitlines() or [""])[-1]

    def plan(**k):
        json.dump({**base, **k}, open(tmp + "/plan.json", "w"))
        return tmp + "/plan.json"

    def states():
        r = subprocess.run([sys.executable, CMD, "show", "demo"], capture_output=True, text=True, env={**os.environ, "JOURNAL_CONFIG": tmp + "/journal.json"})
        return {l.split()[-1]: l[:10].strip() for l in r.stdout.splitlines()}

    log = lambda: [json.loads(l) for l in open(tmp + "/runs/demo/log.jsonl")]
    for name, k in {"no steps": {"steps": []}, "a path as the run": {"run": "../x"}, "a relative folder": {"dir": "work"}, "no expected text": {"steps": [{"name": "a", "check": "true"}]},
                    "a repeated step": {"steps": [base["steps"][0]] * 2}}.items():
        check(f"a plan with {name} is refused", run("start", plan(**k))[0], 1)
    check("nothing is written for a refused plan", os.path.exists(tmp + "/runs"), False)
    check("start", run("start", plan()), (0, "demo: started, 5 steps"))
    check("start again changes nothing", run("start", plan()), (0, "demo: already started, unchanged"))
    check("open", run("open", "demo", "file"), (0, "demo/file: open"))
    check("open tells a check that cannot fail", run("open", "demo", "empty"), (0, "demo/empty: open; its check ALREADY PASSES, so it cannot show this step's work"))
    check("and records it", log()[-1].get("passed_before"), True)
    check("an unfinished step fails", run("check", "demo", "file"), (1, "demo/file: FAIL"))
    open(work + "/out.txt", "w").write("ready\n")
    check("the same step passes after the work", run("check", "demo", "file"), (0, "demo/file: PASS"))
    for s, why in (("liar", "prints FAIL and exits 0"), ("exits", "prints PASS and exits 3"), ("hangs", "does not end")):
        check(f"a check that {why} fails", run("check", "demo", s), (1, f"demo/{s}: FAIL"))
    check("an unknown step is an error", run("check", "demo", "none")[0], 1)
    check("an unknown run is an error", run("show", "none")[0], 1)
    check("no way to name a result", run("done", "demo", "liar")[0], 1)
    check("states", states(), {"file": "done", "liar": "failed", "exits": "failed", "hangs": "failed", "empty": "open"})
    check("events carry the session", {e["session"] for e in log()}, {"s1"})
    softer = [{**base["steps"][0], "expect": "."}, *base["steps"][1:4]]
    check("a changed plan names the steps", run("start", plan(steps=softer)), (0, "demo: plan changed: empty, file"))
    check("a done step with a changed check is open again", states()["file"], "open")
    check("wait", run("wait", "demo", "a key touch"), (0, "Not done: file, liar, exits, hangs. What does not depend on the owner is done before the turn ends."))
    check("wait is recorded with its reason", (log()[-1]["event"], log()[-1]["what"]), ("waiting for the owner", "a key touch"))
    check("and needs one", run("wait", "demo", " "), (1, "progress: say what only the owner can do"))
    check("all runs", run("show"), (0, "demo: 0 of 4 steps done"))

print(f"{checks - bad} of {checks} checks pass")
sys.exit(int(bool(bad)))
