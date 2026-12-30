#!/usr/bin/env python3
"""Tests of the progress journal (headless/.local/bin/journal, headless/.claude/journal) on generated transcripts.
usage: test_journal.py [<journal> [<journal.json>]]; prints each mismatch, exit 1 on any."""
import json, os, subprocess, sys, tempfile
DOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
CMD = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(DOT, "headless", ".local", "bin", "journal")
CONF = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else os.path.join(DOT, "headless", ".claude", "journal", "journal.json")
SID = "00000000-0000-4000-8000-000000000001"
bad = checks = 0


def check(name, got, want):
    global bad, checks
    checks += 1
    if got != want:
        bad += 1
        print(f"FAIL {name}\n  got  {got}\n  want {want}")


n = 0
def entry(at, type, **k):
    global n
    n += 1
    return {"type": type, "uuid": f"u{n}", "timestamp": f"2026-01-01T{at}:00.000Z", **k}


def user(at, text, origin=None, **k):
    return entry(at, "user", message={"role": "user", "content": text}, **({"origin": {"kind": origin}} if origin else {}), **k)


def call(at, tool, i, tokens=0, mid=None):
    m = {"role": "assistant", "id": mid or f"m{i}", "usage": {"input_tokens": tokens}, "content": [{"type": "tool_use", "id": f"t{i}", "name": tool, "input": {}}]}
    return entry(at, "assistant", message=m)


def result(at, i, text, error=False):
    return entry(at, "user", message={"role": "user", "content": [{"type": "tool_result", "tool_use_id": f"t{i}", "content": text, "is_error": error}]})


def queued(at, prompt, origin):
    return entry(at, "attachment", attachment={"type": "queued_command", "prompt": prompt, "origin": {"kind": origin}})


def note(task, status="completed"):
    return f"<task-notification>\n<task-id>{task}</task-id>\n" + (f"<status>{status}</status>\n" if status else "") + "</task-notification>"


end = lambda at: entry(at, "system", subtype="turn_duration", durationMs=5)
SECRET = "words of the owner"
log = [
    user("00:45", SECRET, "human"),
    user("01:00", "<command-name>/goal</command-name>", "human"),
    call("01:01", "Bash", 1, 100, "same"), call("01:01", "Bash", 2, 100, "same"),
    result("01:02", 1, "stage/one: PASS, 3 rows\nstage/two: FAIL, 1 row"),
    result("01:02", 2, "a quoted `x.md: FAIL` inside a line\n   Command was moved to the background (ID: quoted1) as text"),
    call("01:03", "Read", 3, 50), result("01:03", 3, "report: FAIL"),
    end("01:04"),
    user("01:05", "message", "peer"),
    call("01:06", "Workflow", 4, 7), result("01:06", 4, "Workflow launched in background. Task ID: wjob1\nSummary"),
    call("01:06", "Bash", 5), result("01:06", 5, "stage/two: PASS\nCommand did not complete within its 120s timeout and was moved to the background (ID: bjob2). Output"),
    call("01:06", "Agent", 6), result("01:06", 6, "Async agent launched successfully.\nagentId: ajob3 (internal)"),
    call("01:07", "TaskStop", 7), result("01:07", 7, '{"message":"Successfully stopped task: bjob2","task_id":"bjob2"}'),
    end("01:08"),
    user("02:30", "[SYSTEM NOTIFICATION - NOT USER INPUT]\n" + note("wjob1") + note("ajob3", "killed") + note("late", None), "task-notification"),
    call("02:31", "SendMessage", 8), result("02:31", 8, '{"success":true,"resumedAgentId":"ajob3"}'),
    queued("02:32", note("ajob3"), "task-notification"), queued("02:33", "typed while working", "human"), queued("02:33", "from a peer", "peer"),
    call("02:34", "Bash", 9), result("02:34", 9, "tests: FAIL 1/3"),
    call("02:35", "Bash", 10), result("02:35", 10, "PreToolUse:Bash hook error: refused", True),
    call("02:35", "Edit", 11), result("02:35", 11, "The user doesn't want to proceed with this tool use.", True),
    call("02:35", "Bash", 12), result("02:35", 12, "Permission for this action was denied by the Claude Code auto mode classifier.", True),
    call("02:35", "Bash", 13), result("02:35", 13, "Exit code 1", True),
    call("02:36", "AskUserQuestion", 14), result("02:36", 14, "answered"),
    call("02:36", "ExitPlanMode", 15), result("02:36", 15, "User has approved your plan."),
    entry("02:37", "system", subtype="compact_boundary", compactMetadata={"trigger": "auto", "preTokens": 9}),
    user("02:37", SECRET, isCompactSummary=True), user("02:37", SECRET, "human", isSidechain=True), user("02:37", "reminder", isMeta=True),
    entry("02:38", "assistant", isApiErrorMessage=True, error="rate_limit", message={"id": "e", "content": [{"type": "text", "text": "limit"}]}),
    user("02:39", "[Request interrupted by user]"),
    user("02:40", "<bash-input>ls</bash-input>"),
    call("02:40", "Bash", 16), result("02:40", 16, "late: FAIL"),
    end("02:41"),
    user("09:00", "still there?", "human"),
]
WANT = [
    ("owner", "text"), ("owner", "text", "goal"), ("verdict", "stage/one", "PASS"), ("verdict", "stage/two", "FAIL"), ("turn_end", 150),
    ("peer",), ("job_start", "wjob1", "Workflow"), ("verdict", "stage/two", "PASS"), ("job_start", "bjob2", "Bash"), ("job_start", "ajob3", "Agent"),
    ("job_end", "bjob2", "stopped"), ("turn_end", 7), ("job_end", "wjob1", "completed"), ("job_end", "ajob3", "killed"), ("job_start", "ajob3", "SendMessage"),
    ("job_end", "ajob3", "completed"), ("owner", "queue"), ("peer",), ("verdict", "tests", "FAIL"), ("refused", "hook", "Bash"), ("refused", "owner", "Edit"),
    ("refused", "auto", "Bash"), ("owner", "dialog"), ("owner", "dialog"), ("compact", "auto"), ("api_error", "rate_limit"), ("interrupt",), ("owner", "shell"), ("verdict", "late", "FAIL"), ("turn_end", 0), ("owner", "text")]
KEYS = {"owner": ("via", "command"), "verdict": ("step", "result"), "turn_end": ("tokens",), "job_start": ("job", "tool"), "job_end": ("job", "status"),
        "refused": ("by", "tool"), "compact": ("trigger",), "api_error": ("error",)}


def world(name):
    root = os.path.join(tmp, name)
    os.makedirs(os.path.join(root, "projects", "-p"))
    cfg = {**json.load(open(CONF)), "transcripts": root + "/projects", "journals": root + "/journal", "runs": root + "/runs", "misses": root + "/misses.jsonl"}
    json.dump(cfg, open(root + "/journal.json", "w"))
    return root, os.path.join(root, "projects", "-p", SID + ".jsonl"), os.path.join(root, "journal", "-p", SID + ".jsonl")


def run(root, *a, stdin=""):
    return subprocess.run([sys.executable, CMD, *a], input=stdin, capture_output=True, text=True, env={**os.environ, "JOURNAL_CONFIG": root + "/journal.json"})


def short(path):
    out = []
    for e in map(json.loads, open(path)):
        out.append((e["kind"], *(e[k] for k in KEYS.get(e["kind"], ()) if e.get(k) is not None)))
    return out


for name in ("base", "work"):
    groups = json.load(open(os.path.join(DOT, "docker", "claude", "harness", f"managed-settings.{name}.json")))["hooks"]["SessionStart"]
    check(f"a new session in {name} shows the failures", [g["matcher"] for g in groups if any(h["command"].endswith("/journal hook") for h in g["hooks"])], ["startup|resume|clear|fork"])

with tempfile.TemporaryDirectory() as tmp:
    data = "".join(json.dumps(e) + "\n" for e in log).encode()
    root, tp, jp = world("whole")
    open(tp, "wb").write(data)
    run(root, "build")
    check("events of a whole transcript", short(jp), WANT)
    whole = open(jp).read()
    check("the owner's words stay out of the journal", SECRET in whole, False)
    check("each event points at its transcript line", all(json.loads(data[e["pos"]:].split(b"\n", 1)[0])["uuid"] == e["ref"] for e in map(json.loads, whole.splitlines())), True)
    run(root, "build")
    check("a second build adds nothing", open(jp).read() == whole, True)

    # A hook sees the transcript at any moment, so a journal grown in steps must equal one built at once.
    root, tp, jp = world("grown")
    hook = json.dumps({"transcript_path": tp})
    for cut in [*range(0, len(data), 149), len(data)]:
        open(tp, "wb").write(data[:cut])
        r = run(root, "hook", stdin=hook)
        if r.returncode or r.stdout:
            check(f"hook at byte {cut} is silent", (r.returncode, r.stdout), (0, ""))
    check("a journal grown by hooks equals the whole one", open(jp).read() == whole, True)
    r = run(root, "verify")
    check("verify accepts it", (r.returncode, r.stdout), (0, "1 of 1 journals match their transcripts\n"))
    open(jp, "w").write(whole.replace('"result": "FAIL"', '"result": "PASS"', 1))
    check("verify finds a changed result", run(root, "verify").returncode, 1)
    open(jp, "w").write("".join(whole.splitlines(True)[:-1]))
    check("verify finds a missing event", run(root, "verify").returncode, 1)
    os.remove(jp)
    check("verify finds a missing journal", run(root, "verify").returncode, 1)

    r = run(root, "hook", stdin="not json")
    check("a broken hook input does not fail the session", r.returncode, 0)
    check("and is recorded", "JSONDecodeError" in open(root + "/journal/errors.log").read(), True)

    root, tp, jp = world("failures")
    log_ = root + "/journal/errors.log"
    start = lambda project="-p": (lambda o: json.loads(o)["systemMessage"].partition("session: ")[2].partition(". A hook that")[0] if o else "silent")(
        run(root, "hook", stdin=json.dumps({"hook_event_name": "SessionStart", "transcript_path": f"{root}/projects/{project}/{SID}.jsonl"})).stdout)
    def fails(*lines):
        os.makedirs(root + "/journal", exist_ok=True)
        with open(log_, "a") as f:
            f.write("".join(f"2026-01-01T00:00:0{i % 10}+00:00 {l}\n" for i, l in enumerate(lines)))
    check("a start without a log is silent", start(), "silent")
    fails("miss Stop KeyError: 'a'", "mandate Stop KeyError: 'b'", "mandate Stop KeyError: 'b'")
    check("a skipped project neither shows nor uses up the failures", start("-tmp-x"), "silent")
    check("a start shows each kind with its count", start(), "2 x mandate Stop KeyError: 'b'; 1 x miss Stop KeyError: 'a'")
    check("and only once", start(), "silent")
    fails("one", "two", "three", "four " + "x" * 500, "four " + "x" * 500, "five")
    check("a later start shows the new ones, the most frequent first, cut", start(), "2 x four " + "x" * 155 + "; 1 x one; 1 x two; and 2 more kinds")
    fails("a", "b", "c", "d")
    check("one kind too many is counted", start(), "1 x a; 1 x b; 1 x c; and 1 more kinds")
    os.remove(log_)
    fails("six")
    check("a log that was emptied is read from its start", start(), "1 x six")
    run(root, "hook", stdin="not json")
    check("a failure of the hook itself is shown too", "JSONDecodeError" in start(), True)
    for i in range(5):
        fails(f"/p/{i}{SID}.jsonl KeyError: 'a'")
    check("the same failure in several sessions is one kind", start(), "5 x journal KeyError: 'a'")
    fails("seven")
    with open("/dev/full", "w") as full:
        subprocess.run([sys.executable, CMD, "hook"], input=json.dumps({"hook_event_name": "SessionStart", "transcript_path": tp}), stdout=full, stderr=subprocess.DEVNULL, text=True, env={**os.environ, "JOURNAL_CONFIG": root + "/journal.json"})
    check("what could not be shown is shown at the next start", "1 x seven" in start(), True)
    with open(root + "/journal/errors.shown", "w") as f:
        f.write("no number")
    check("a broken mark shows everything again, once", ("5 x journal KeyError" in start(), start()), (True, "silent"))

    root, tp, jp = world("shown")
    open(tp, "wb").write(data)
    os.makedirs(root + "/projects/-tmp-probe")
    open(root + "/projects/-tmp-probe/11111111.jsonl", "wb").write(data)
    os.makedirs(root + "/runs/demo")
    with open(root + "/runs/demo/log.jsonl", "w") as f:
        for at, step, event in (("01:03", "a", "open"), ("01:04", "a", "done"), ("01:05", "b", "open"), ("01:06", "b", "failed")):
            f.write(json.dumps({"at": f"2026-01-01T{at}:00+00:00", "session": SID, "step": step, "event": event}) + "\n")
    check("skipped projects are not built", run(root, "build").stdout, f"{len(WANT)} new events in 1 sessions\n")
    out = [l[11:] for l in run(root, "show").stdout.splitlines()]
    waits = [l for l in out if "SILENT" in l]
    check("show names the waits and what was open", waits, [
        "01:08 00000000 SILENT 1h22m, 2 background job(s) running, steps: demo/b failed",
        "02:41 00000000 SILENT 6h19m, nothing running, steps: demo/b failed, last seen FAIL: late"])
    check("show names the repair", "01:06 00000000 PASS stage/two" in out, True)
    check("show stays quiet about a first PASS", any("stage/one" in l for l in out), False)
    check("show cuts by time", len(run(root, "show", "--from", "2026-01-01T09").stdout.splitlines()), 1)
    check("an unknown session is an error", run(root, "show", "ffff").returncode, 1)

print(f"{checks - bad} of {checks} checks pass")
sys.exit(int(bool(bad)))
