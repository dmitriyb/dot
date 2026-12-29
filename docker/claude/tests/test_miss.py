#!/usr/bin/env python3
"""Tests of the miss command and its hooks (headless/.local/bin/miss) on generated transcripts. usage: test_miss.py [<miss>]
Prints each mismatch, exit 1 on any. The command loads the `journal` that stands beside it."""
import fcntl, json, os, shutil, subprocess, sys, tempfile, time
DOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
BIN, CONF = os.path.join(DOT, "headless", ".local", "bin"), os.path.join(DOT, "headless", ".claude", "journal")
CMD = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(BIN, "miss")
SID, OTHER = "00000000-0000-4000-8000-000000000001", "00000000-0000-4000-8000-000000000002"
bad = checks = 0


def check(name, got, want):
    global bad, checks
    checks += 1
    if got != want:
        bad += 1
        print(f"FAIL {name}\n  got  {got!r}\n  want {want!r}")


class World:
    def __init__(self, tmp, name):
        self.root, self.n = os.path.join(tmp, name), 0
        os.makedirs(self.root + "/bin")
        os.makedirs(self.root + "/projects/-p")
        for f in ("journal", "progress", "mandate", "miss-review"):
            shutil.copy(os.path.join(BIN, f), self.root + "/bin/" + f)
        shutil.copy(CMD, self.root + "/bin/miss")
        for f in ("miss.md", "good.md"):
            shutil.copy(os.path.join(CONF, f), self.root)
        cfg = {**json.load(open(os.path.join(CONF, "journal.json"))), "transcripts": self.root + "/projects", "journals": self.root + "/journal", "runs": self.root + "/runs", "misses": self.root + "/state/misses.jsonl", "corrections": self.root + "/state/corrections.jsonl"}
        json.dump(cfg, open(self.root + "/journal.json", "w"))

    def path(self, sid=SID):
        return f"{self.root}/projects/-p/{sid}.jsonl"

    def write(self, type, sid=SID, **k):
        self.n += 1
        with open(self.path(sid), "a") as f:
            f.write(json.dumps({"type": type, "uuid": f"u{self.n}", "timestamp": f"2026-01-01T10:{self.n:02d}:00.000Z", **k}) + "\n")

    def says(self, text, sid=SID):
        self.write("assistant", sid, message={"id": f"m{self.n}", "content": [{"type": "text", "text": text}]})

    def runs(self, command):
        self.write("assistant", message={"id": f"m{self.n}", "content": [{"type": "tool_use", "id": f"t{self.n}", "name": "Bash", "input": {"command": command}}]})

    def types(self, text, origin="human", prompt="p"):
        self.write("user", message={"content": text}, origin={"kind": origin}, promptId=prompt)

    def queues(self, text):
        self.write("attachment", attachment={"type": "queued_command", "prompt": text, "origin": {"kind": "human"}})

    def dialog(self, answer, multi=False, notes=None, tool="AskUserQuestion"):
        q = {"question": "Which?", "multiSelect": multi, "options": [{"label": "A"}, {"label": "miss: offered by the model"}]}
        self.write("assistant", message={"id": f"m{self.n}", "content": [{"type": "tool_use", "id": f"d{self.n}", "name": tool, "input": {"questions": [q]}}]})
        self.write("user", promptId="p", message={"content": [{"type": "tool_result", "tool_use_id": f"d{self.n - 1}", "content": f'The user answered: "Which?"="{answer}"'}]},
                   toolUseResult={"questions": [q], "answers": {"Which?": answer}, "annotations": {"Which?": {"notes": notes}} if notes else {}})

    def call(self, *a, stdin="", cmd="miss", session=SID):
        r = subprocess.run([sys.executable, f"{self.root}/bin/{cmd}", *a], input=stdin, capture_output=True, text=True, env={**os.environ, "JOURNAL_CONFIG": self.root + "/journal.json", "CLAUDE_CODE_SESSION_ID": session})
        return r.returncode, (r.stdout + r.stderr).strip()

    def hook(self, event, **k):
        code, out = self.call("hook", stdin=json.dumps({"hook_event_name": event, "session_id": SID, "transcript_path": self.path(), **k}))
        if code:
            return f"exit {code}: {out}"
        o = json.loads(out) if out else {}
        return o.get("reason") if o.get("decision") == "block" else (o.get("hookSpecificOutput") or {}).get("additionalContext")

    def submit(self, text, prompt="p", origin="human"):
        """As Claude Code does it: the hook first, the transcript line after."""
        out = self.hook("UserPromptSubmit", prompt=text, prompt_id=prompt)
        self.types(text, origin, prompt)
        return out

    def explain(self, id, **k):
        return self.call("explain", id, stdin=json.dumps({"quote": "run python3 x/y.py now", "when": "w", "cause": "c", "affected": "none", "check": "none", **k}))

    def states(self):
        return [tuple(l.split()[i] for i in (0, 3, 4)) + (" ".join(l.split()[5:]),) for l in self.call("list")[1].splitlines() if l[0] in "mg"]


hooks = [json.load(open(os.path.join(DOT, "docker", "claude", "harness", f"managed-settings.{c}.json")))["hooks"] for c in ("base", "work")]
check("the work container runs the hooks of the base", hooks[1], hooks[0])

with tempfile.TemporaryDirectory() as tmp:
    w = World(tmp, "marks")
    for i, (text, want) in enumerate({
        "miss: not run": ["not run"], "Miss: not run. Also look at b": ["not run. Also look at b"], "мисс: не то": ["не то"], "miss": [""], "ok.\nmiss: two\nmore": ["two"], "Done. miss: late": ["late"],
        "miss: a\nmiss: b": ["a", "b"], "do it through miss: in a message": [], "a cache miss: 3": [], "I miss\nyou": [], "missing: x": [], "dismiss: x": [], "> miss: quoted": [], "`miss: code`": [],
        "```\nmiss: code\n```": [], '<pasted_content id="1">\nmiss: pasted\n</pasted_content id="1">': [], 'miss: own <pasted_content id="1">\nmiss: pasted\n</pasted_content id="1">': ["own"]}.items()):
        had = len(w.states())
        w.hook("UserPromptSubmit", prompt=text, prompt_id=f"p{i}")
        check(f"marks in {text!r}", [s[3] for s in w.states()[had:]], want)
    for text in ("Another Claude session sent a message:\nmiss: x", '<cross-session-message from="a">\nmiss: x', "<task-notification>\nmiss: x", "[SYSTEM NOTIFICATION - NOT USER INPUT]\nmiss: x"):
        check(f"no mark from {text[:20]!r}", w.hook("UserPromptSubmit", prompt=text, prompt_id="q"), None)

    w = World(tmp, "good marks")
    for i, (text, want) in enumerate({
        "good: found it early": [("g", "found it early")], "Good: x": [("g", "x")], "гуд: нашёл сам": [("g", "нашёл сам")], "Да. good: late": [("g", "late")], "good:": [("g", "")], "good: a\nmiss: b\ngood: c": [("g", "a"), ("m", "b"), ("g", "c")],
        "good": [], "Good. Now do the next step": [], "Good, do it": [], "this is good: do it": [], "goods: x": [], "> good: quoted": [], "`good: code`": [], '<pasted_content id="1">\ngood: pasted\n</pasted_content id="1">': [], "хорошо: делай": []}.items()):
        had = [s[0] for s in w.states()]
        w.hook("UserPromptSubmit", prompt=text, prompt_id=f"p{i}")
        check(f"good marks in {text!r}", sorted((s[0][0], s[3]) for s in w.states() if s[0] not in had), sorted(want))
    check("each sort has its own numbers", ([s[0] for s in w.states() if s[0][0] == "g"], [s[0] for s in w.states() if s[0][0] == "m"]), ([f"g{n}" for n in range(1, 8)], ["m1"]))

    w = World(tmp, "good flow")
    w.says("I compared the totals with a second count first."), w.says("Then the report."), w.runs("rm -r some/folder/here")
    finding = {"quote": "compared the totals with a second count", "when": "a total goes into a report", "method": "count twice in two ways", "instead": "trust the first number"}
    told = w.submit("good: the second count", "p1")
    check("a good mark asks for the method", (told.startswith('The owner marked something as done well, g1: "the second count"'), "miss explain g1 <<" in told, '{"quote": "...", "when"' in told and '"method"' in told, w.path() in told), (True, True, True, True))
    check("the turn does not end without it", (w.hook("Stop") or "").startswith("The owner marked something as done well, g1"), True)
    for name, o in (("a mistake's finding", {"quote": finding["quote"], "when": "w", "cause": "c", "affected": "a", "check": "k"}), ("no method", {**finding, "method": " "}), ("no situation", {k: v for k, v in finding.items() if k != "when"}), ("an invented quote", {**finding, "quote": "words nobody ever said"})):
        check(f"{name} is refused", (w.call("explain", "g1", stdin=json.dumps(o))[0], w.states()[0][2]), (1, "open"))
    check("the method", w.call("explain", "g1", stdin=json.dumps(finding)), (0, "g1: explained, made 2026-01-01 10:01 UTC"))
    check("then the turn ends", w.hook("Stop"), None)
    check("the list shows it", w.call("list")[1].splitlines(), ["g1    2026-01-01 10:01 owner explained the second count", "      when: a total goes into a report", "      method: count twice in two ways", "      instead: trust the first number"])
    check("with the conversation kept", "compared the totals" in json.loads(open(w.root + "/state/misses.jsonl").read().splitlines()[-1])["excerpt"], True)
    check("a mistake does not take a method", (w.submit("miss: the report", "p2") and w.call("explain", "m1", stdin=json.dumps(finding))[1]), "miss: the object needs exactly quote, when, cause, affected, check, all non-empty")
    w.call("explain", "m1", stdin=json.dumps({"quote": "Then the report.", "when": "a report is due", "cause": "haste", "affected": "none", "check": "none"}))
    check("the agent has no way to praise itself", (w.call("self", stdin=json.dumps({**finding, "text": "well done"}))[0], w.call("good", stdin=json.dumps(finding))[0], len(w.states())), (1, 1, 2))
    check("after compaction both come back, apart", w.hook("SessionStart", source="compact"), "Mistakes marked in this session, do not repeat them:\n- m1 (explained) the report When: a report is due Cause: haste\n\nMarked by the owner as done well in this session, do it again where it fits:\n- g1 (explained) the second count When: a total goes into a report Method: count twice in two ways")
    w.submit("good: the folder", "p3")
    check("a dispute of praise", w.call("explain", "g2", stdin=json.dumps({"quote": "rm -r some/folder", "dispute": "it was never checked"}))[1].startswith("g2: disputed"), True)
    w.call("build", cmd="journal")
    check("the journal shows it where it was done", "2026-01-01 10:01 00000000 GOOD g1 by owner, explained: the second count" in w.call("show", cmd="journal")[1], True)
    state = lambda: {s[0]: s[2] for s in w.states()}
    w.submit("miss cancel", "p4")
    check("the last miss is not the last good", state(), {"g1": "explained", "m1": "withdrawn", "g2": "disputed"})
    w.submit("good cancel", "p5")
    check("a good is withdrawn by its own word", state(), {"g1": "explained", "m1": "withdrawn", "g2": "withdrawn"})
    w.submit("good отмена G1", "p6")
    check("or by its id", state()["g1"], "withdrawn")
    check("nothing is left to recall", w.hook("SessionStart", source="compact"), None)
    w = World(tmp, "good late")
    w.says("some earlier words of the model"), w.queues("good: typed while it worked\nmiss: typed while it worked")
    check("typed during work both are found at the end", sorted(l.split(" as ")[1][:16] for l in (w.hook("Stop") or "").splitlines() if l.startswith("The owner marked")), ["done well, g1: \"", "m1: \"typed while"])
    w.hook("Stop")
    check("and once", [s[3] for s in w.states()], ["typed while it worked"] * 2)
    w.dialog("good: in a dialog"), w.hook("Stop")
    check("in a dialog too", w.states()[-1][:2] + w.states()[-1][3:], ("g2", "owner", "in a dialog"))
    check("no hook failed", os.path.exists(w.root + "/journal/errors.log"), False)

    w = World(tmp, "one word, two sorts")
    w.hook("UserPromptSubmit", prompt="miss: same", prompt_id="p1"), w.queues("good: same"), w.hook("Stop")
    check("praise is not taken for a mistake with the same words", [s[0] for s in w.states()], ["m1", "g1"])

    w = World(tmp, "with a review")
    def log(**k):
        os.makedirs(w.root + "/state", exist_ok=True)
        with open(w.root + "/state/corrections.jsonl", "a") as f:
            f.write(json.dumps({"at": "2026-01-01T09:00:00.000Z", **k}) + "\n")
    w.says("some words of the model"), w.submit("miss: one", "p1"), w.explain("m1", quote="some words of the model")
    check("no review, nothing about one", w.hook("SessionStart", source="compact"), "Mistakes marked in this session, do not repeat them:\n- m1 (explained) one When: w Cause: c")
    log(event="review", session=OTHER)
    check("nor about another session's", "miss-review" in w.hook("SessionStart", source="compact"), False)
    log(event="review", session=SID), log(event="single", marks=["m1"])
    check("after a compaction the open review comes back", w.hook("SessionStart", source="compact").split("\n\n")[1], "A miss-review is open in this session, led by the skill of that name. Next: show the owner the singles, miss-review show singles, then miss-review done")
    log(event="kind", kind="guesses", misses=["m1"]), log(event="fix", kind="guesses", state="proposed", when="a number is given", text="t"), log(event="fix", kind="guesses", state="agreed", id="c1")
    check("a correction that is not on is not named", "guesses" in w.submit("miss: two", "p2"), False)
    log(event="fix", kind="guesses", state="on", id="c1")
    named = "Corrections are on for the groups below. If this mistake is one of them, say so to the owner and record it after the finding: miss-review kind <group> <id>\n- guesses: when a number is given"
    told = w.submit("miss: three", "p3")
    check("one that is on is named with a new mistake, after its task", (told.startswith("The owner marked a mistake as m3"), told.endswith(named)), (True, True))
    check("not with praise, nor with an ordinary message", ("guesses" in w.submit("good: four", "p4"), w.submit("go on", "p5")), (False, None))
    w.queues("miss: typed while it worked")
    check("and when the turn is held", w.hook("Stop").count(named), 1)
    w.explain("m2", quote="some words of the model"), w.explain("m3", quote="some words of the model"), w.explain("m4", quote="some words of the model")
    log(event="done")
    check("no hook failed", os.path.exists(w.root + "/journal/errors.log"), False)
    with open(w.root + "/state/corrections.jsonl", "a") as f:
        f.write("{broken\n")
    check("a broken review does not cost the mark", (w.submit("miss: five", "p6") or "").startswith("The owner marked a mistake as m5"), True)
    check("nor what is recalled", (w.hook("SessionStart", source="compact") or "").startswith("Mistakes marked in this session"), True)
    check("and is recorded", [l.split()[2:4] for l in open(w.root + "/journal/errors.log")], [["running", "JSONDecodeError:"], ["resume", "JSONDecodeError:"]])

    w = World(tmp, "excerpt")
    long = " ".join(f"word{i}" for i in range(400))
    w.types("please test it"), w.says("I will."), w.says(long + "\nall of it\nis tested. " + long), w.runs(long + " run python3 x/y.py now"), w.types("no, it is not")
    kept = lambda id: json.loads([l for l in open(w.root + "/state/misses.jsonl") if f'"{id}"' in l][-1])
    w.submit("miss: not tested"), w.explain("m1", quote="all of it is tested.")
    text = kept("m1")["excerpt"].splitlines()
    check("the conversation is kept with the miss", [l.split("] ", 1)[1].split(": ")[0] for l in text], ["OWNER", "ASSISTANT", "ASSISTANT", "call", "OWNER", "OWNER"])
    check("on both sides of the mistake", (text[0].endswith("please test it"), text[4].endswith("no, it is not")), (True, True))
    check("the quote is in it, however deep in a message", ("] ASSISTANT: ... " in text[2], "word399 all of it is tested. word0" in text[2], len(text[2]) < 1300), (True, True, True))
    check("a message without the quote is shown from its start", "call: Bash word0 word1" in text[3], True)
    w.call("self", stdin=json.dumps({"quote": "run python3 x/y.py now", "text": "t", "when": "w", "cause": "c", "affected": "a", "check": "k"}))
    check("a found one keeps it too, a command's quote included", "run python3 x/y.py now" in kept("m2")["excerpt"], True)
    w.submit("miss: wrong"), w.call("explain", "m3", stdin=json.dumps({"quote": "all of it is tested.", "dispute": "it was"}))
    check("and a disputed one", (kept("m3")["event"], "all of it is tested." in kept("m3")["excerpt"]), ("disputed", True))
    w.runs(command := "cat " + "x" * 320), w.runs("ls " + "y" * 400), w.submit("miss: a long one"), w.explain("m4", quote=command)
    text = [l.split("] ", 1)[1] for l in kept("m4")["excerpt"].splitlines()]
    check("a quote longer than the limit is shown from its start", [l[:20] for l in text if "xxx" in l], ["call: ... Bash cat x"])
    check("and the messages without it from theirs", [l[:14] for l in text if "yyy" in l], ["call: Bash ls "])
    check("where is still a session and a time", kept("m1")["where"], [SID, "2026-01-01T10:03:00.000Z"])
    check("the list does not print it", "please test it" in w.call("list")[1], False)

    w = World(tmp, "flow")
    w.says("First, run python3 x/y.py\n now.")
    w.runs("rm -r some/folder/here")
    for i in range(10):
        w.types("go on", prompt=f"g{i}")
        w.says(f"step {i}")
    check("an ordinary message adds nothing", w.submit("thanks", "p0"), None)
    check("and the turn ends", w.hook("Stop"), None)
    check("a mark tells the model what to do", w.submit("miss: never tried the command", "p1").startswith('The owner marked a mistake as m1: "never tried the command"'), True)
    check("the turn does not end unexplained", "miss explain m1 <<" in (w.hook("Stop") or ""), True)
    check("an invented quote is refused", w.explain("m1", quote="words nobody ever said")[0], 1)
    check("a short quote is refused", w.explain("m1", quote="step 3")[0], 1)
    check("the owner's words are not a place", w.explain("m1", quote="never tried the command")[0], 1)
    check("an empty cause is refused", w.explain("m1", cause=" ")[0], 1)
    check("an unknown miss is refused", w.explain("m9"), (1, "miss: no owner's mark m9"))
    for name, o in (("a list", [1]), ("a missing key", {"quote": "run python3 x/y.py now"}), ("a number", {"quote": "run python3 x/y.py now", "when": "w", "cause": 1, "affected": "a", "check": "c"}), ("an unknown key", {"quote": "run python3 x/y.py now", "when": "w", "cause": "c", "affected": "a", "check": "c", "more": "d"})):
        code, out = w.call("explain", "m1", stdin=json.dumps(o))
        check(f"{name} is refused", (code, out.startswith("miss: the object needs exactly quote")), (1, True))
    check("what is not JSON is refused", w.call("explain", "m1", stdin="{")[1].startswith("miss: not a JSON object"), True)
    for a in ((), ("explain",), ("explain", "m1", "m2"), ("list", "m1"), ("remove", "m1"), ("remove",)):
        code, out = w.call(*a)
        check(f"usage for {a}", (code, out.startswith("Mistakes marked while they are fresh")), (1, True))
    check("a refusal records nothing", w.states()[0][2], "open")
    check("the quote is found ten messages back", w.explain("m1"), (0, "m1: explained, made 2026-01-01 10:01 UTC"))
    check("then the turn ends", w.hook("Stop"), None)
    check("one message is one miss", w.states(), [("m1", "owner", "explained", "never tried the command")])
    w.submit("miss: deleted it", "p2")
    check("a command can be the quote", w.explain("m2", quote="rm -r some/folder")[1], "m2: explained, made 2026-01-01 10:02 UTC")
    w.submit("miss: wrong number", "p3")
    check("a dispute", w.call("explain", "m3", stdin=json.dumps({"quote": "run python3 x/y.py now", "dispute": "it was right"}))[1].startswith("m3: disputed; only the owner"), True)
    check("a dispute is kept as one", w.states()[2][2], "disputed")
    check("a dispute lets the turn end", w.hook("Stop"), None)
    check("the model has no way to withdraw", w.call("cancel", "m3")[0], 1)
    w.submit("miss отмена", "p4")
    check("the owner withdraws the last", [s[2] for s in w.states()], ["explained", "explained", "withdrawn"])
    check("a withdrawn miss stays so", w.explain("m3")[0], 1)
    w.submit("miss cancel m1", "p5")
    check("the owner withdraws by id", [s[2] for s in w.states()], ["withdrawn", "explained", "withdrawn"])
    check("after compaction the model gets the rest", w.hook("SessionStart", source="compact"), "Mistakes marked in this session, do not repeat them:\n- m2 (explained) deleted it When: w Cause: c")
    w.says("a claim made in the other session", OTHER)
    w.submit("miss: that one", "p6")
    check("a mistake in another session", w.explain("m4", quote="a claim made in the other", session=OTHER[:36])[0], 0)
    check("the model's own", w.call("self", stdin=json.dumps({"text": "own", "quote": "run python3 x/y.py now", "when": "w", "cause": "c", "affected": "none", "check": "none"}))[0], 0)
    check("which needs a session", w.call("self", session="", stdin=json.dumps({"text": "own", "quote": "run python3 x/y.py now", "when": "w", "cause": "c", "affected": "none", "check": "none"})), (1, "miss: no session"))
    check("is counted apart", w.states()[-1], ("m5", "agent", "explained", "own"))
    check("nor is it the owner's to be explained", w.explain("m5"), (1, "miss: no owner's mark m5"))
    check("the list shows the finding or the dispute", w.call("list")[1].splitlines()[4:11], ["m2    2026-01-01 10:02 owner explained deleted it", "      when: w", "      cause: c", "      check: none", "m3    2026-01-01 10:01 owner withdrawn wrong number", "      dispute: it was right", "m4    2026-01-01 10:29 owner explained that one"])
    w.call("build", cmd="journal")
    shown = w.call("show", cmd="journal")[1]
    check("the journal shows a miss where it was made", "2026-01-01 10:01 00000000 MISS m1 by owner, withdrawn: never tried the command" in shown, True)

    w = World(tmp, "late")
    w.says("some earlier words of the model")
    w.queues("miss: typed while it worked")
    check("a message typed during work is found at the end", "m1" in (w.hook("Stop") or ""), True)
    asked = [bool(w.hook("Stop")) for _ in range(3)]
    check("the model is asked three times at most", asked, [True, True, False])
    w.says("words the model said only afterwards")
    check("the place cannot be later than the mark", (w.explain("m1", quote="words the model said only")[0], w.states()[0][2]), (1, "open"))
    w.queues("miss: second")
    w.hook("Stop")
    w.queues("miss cancel")
    for _ in range(3):
        w.hook("Stop")
    check("a cancel typed during work withdraws one", [s[2] for s in w.states()], ["open", "withdrawn"])
    w.submit("miss: looks like the owner", "p1", origin="peer")
    check("another session's message is no miss", (w.hook("Stop"), len(w.states())), (None, 2))
    w.submit("miss: same", "p2"), w.submit("miss: same", "p3")
    w.hook("Stop")
    check("the same words twice are two misses", [s[0] for s in w.states()], ["m1", "m2", "m4", "m5"])
    check("no hook has failed so far", os.path.exists(w.root + "/journal/errors.log"), False)
    check("a broken hook input does not fail the session", w.call("hook", stdin="{"), (0, ""))
    check("and is recorded", "JSONDecodeError" in open(w.root + "/journal/errors.log").read(), True)

    w = World(tmp, "apart")
    other = {"session_id": OTHER, "transcript_path": w.path(OTHER)}
    w.says("something said in this session"), w.says("something said in the other", OTHER)
    check("a cancel with nothing marked does nothing", w.submit("miss cancel"), None)
    w.hook("UserPromptSubmit", prompt="miss: theirs", prompt_id="o", **other)
    w.submit("miss cancel"), w.submit("miss cancel m99")
    check("another session's miss does not hold this one, nor is it recalled, listed or cancelled here", (w.hook("Stop"), w.hook("SessionStart", source="compact"), w.states(), " open " in w.call("list", "--all")[1]), (None, None, [], True))
    w.submit("miss")
    check("a bare mark points at the last reply", "(no words; look at your last reply first)" in w.hook("Stop"), True)
    check("a session's name that fits two is refused", w.explain("m2", quote="something said in", session="0000")[0], 1)
    w.call("self", stdin=json.dumps({"text": "own", "quote": "something said in", "when": "w", "cause": "c", "affected": "a", "check": "c"}))
    w.submit("miss cancel")
    check("the last means the owner's last", [s[2] for s in w.states()], ["withdrawn", "explained"])
    w.queues("miss: own"), w.hook("Stop")
    check("the owner's mark in the model's words is the owner's", w.states()[-1][1:], ("owner", "open", "own"))
    check("no hook failed", os.path.exists(w.root + "/journal/errors.log"), False)

    w = World(tmp, "order")
    w.queues("miss: first"), w.queues("miss cancel"), w.queues("miss: second")
    w.hook("Stop"), w.hook("Stop")
    check("a cancel read again does not reach a later miss", [s[2] for s in w.states()], ["withdrawn", "open"])
    w.write("attachment", isSidechain=True, attachment={"type": "queued_command", "prompt": "miss: aside", "origin": {"kind": "human"}})
    w.hook("UserPromptSubmit", prompt="miss: never sent", prompt_id="p1")
    w.queues("miss: sent instead")
    w.hook("Stop")
    check("a subagent's line is none, and another text is another miss", [s[3] for s in w.states()][2:], ["never sent", "sent instead"])
    w.submit("miss: x\nmiss: x", "p2"), w.hook("Stop"), w.queues("miss: x"), w.hook("Stop")
    check("the same words in one message and again later", [s[3] for s in w.states()][4:], ["x"] * 3)

    w = World(tmp, "odd lines")
    w.types("go")
    w.hook("UserPromptSubmit", prompt="miss: early", prompt_id="p1")
    w.write("user", promptId="p1", message={"content": [{"type": "tool_result", "tool_use_id": "t", "content": "x"}]})
    w.types("miss: early", prompt="p1")
    w.dialog(None), w.dialog("A", multi=True)
    w.write("assistant", message={"id": "r", "content": [{"type": "tool_use", "id": "refused", "name": "AskUserQuestion", "input": {}}]})
    w.write("user", message={"content": [{"type": "tool_result", "tool_use_id": "refused", "is_error": True, "content": "rejected"}]}, toolUseResult="User rejected tool use")
    w.queues("miss: late"), w.queues("a"), w.queues("b"), w.queues("c")
    w.call("build", cmd="journal")
    check("another event asks nothing", w.hook("SessionEnd"), None)
    w.hook("Stop")
    check("unanswered and refused dialogs do not hide other marks", ([(s[0], s[3]) for s in w.states()], os.path.exists(w.root + "/journal/errors.log")), ([("m1", "early"), ("m2", "late")], False))

    w = World(tmp, "history")
    for text in ("miss: before the hooks existed", "a", "b"):
        w.types(text), w.says("ok"), w.write("system", subtype="turn_duration", durationMs=1)
    w.call("build", cmd="journal")
    w.queues("miss: now")
    w.hook("Stop")
    check("only the last turns are read", [s[3] for s in w.states()], ["now"])

    for name, k, want in (("typed", {"answer": "miss: typed"}, ["typed"]), ("typed beside a choice", {"answer": 'A, "miss: beside"', "multi": True}, ["beside"]), ("typed alone, several allowed", {"answer": '"miss: alone"', "multi": True}, ["alone"]),
                          ("a note", {"answer": "A", "notes": "miss: noted"}, ["noted"]), ("an offered label", {"answer": "miss: offered by the model"}, []), ("offered labels", {"answer": "A, miss: offered by the model", "multi": True}, []),
                          ("another tool's answer", {"answer": "miss: typed", "tool": "mcp__x__ask"}, [])):
        w = World(tmp, "dialog " + name)
        w.types("choose")
        w.dialog(**k)
        out = w.hook("Stop")
        w.hook("Stop")
        check(f"in a dialog: {name}", ([s[3] for s in w.states()], bool(out)), (want, bool(want)))
    w = World(tmp, "dialog cancel")
    w.queues("miss: first"), w.queues("miss: second")
    w.dialog("miss cancel")
    w.hook("Stop"), w.hook("Stop")
    check("in a dialog: a cancel withdraws one", [s[2] for s in w.states()], ["open", "withdrawn"])

    w = World(tmp, "quotes")
    check("an arrow before any transcript exists", "m1" in (w.hook("UserPromptSubmit", prompt="miss: early <- here", prompt_id="p0") or ""), True)
    w.says("What stays:\n- `miss:` in a refusal is **not** recorded. Seen once.\n- the rest\nThen `miss cancel` withdraws it.")
    for text, want in (("miss: in a refusal is not recorded. Seen once. <- why does it stay?", []), ("miss: in a refusal is not recorded.  Seen once.\n- the rest <- why?", []), ("miss: in a refusal is not recorded. <- why?\nmiss: a real one", ["a real one"]),
                       ("miss: in a refusal is not recorded", ["in a refusal is not recorded"]), ("miss: my own words <- here", ["my own words <- here"]), ("miss cancel withdraws it <- does it?", [])):
        had = len(w.states())
        w.submit(text, f"p{w.n}"), w.hook("Stop"), w.queues(text), w.hook("Stop")
        check(f"the assistant's words copied: {text!r}", ([s[3] for s in w.states()][had:], {s[2] for s in w.states()}), (want * 2, {"open"}))
    w.queues("miss: said only later <- x"), w.says("miss: said only later"), w.hook("Stop")
    check("words said after the mark are no source of it", w.states()[-1][3], "said only later <- x")

    template = "The user wants to clarify these questions.\n    Questions asked:\n- \"Really?\nmiss: in the question\"\n  (No answer provided)"
    for name, k, want in (("the owner's words", {"toolDenialKind": "user-rejected", "userFeedback": "miss: refused"}, ["refused"]), ("no words", {"toolDenialKind": "user-rejected"}, []), ("the dialog's template", {"toolDenialKind": "user-rejected", "userFeedback": template}, []),
                          ("a tool's output that looks alike", {}, []), ("a hook's refusal", {"toolDenialKind": "hook", "userFeedback": "miss: refused"}, [])):
        w = World(tmp, "refusal " + name)
        w.types("go")
        w.write("user", promptId="p", message={"content": [{"type": "tool_result", "tool_use_id": "t", "is_error": True, "content": "The user doesn't want to proceed with this tool use. To tell you how to proceed, the user said:\nmiss: refused"}]}, toolUseResult="Error: x", **k)
        out = w.hook("Stop")
        w.hook("Stop")
        check(f"in a refusal: {name}", ([s[3] for s in w.states()], bool(out), os.path.exists(w.root + "/journal/errors.log")), (want, bool(want), False))
    w = World(tmp, "refusal cancel")
    w.queues("miss: first")
    w.write("user", message={"content": []}, toolDenialKind="user-rejected", userFeedback="miss cancel")
    w.hook("Stop")
    check("in a refusal: a cancel", [s[2] for s in w.states()], ["withdrawn"])

    w = World(tmp, "two sessions")
    os.makedirs(w.root + "/state")
    with open(w.root + "/state/misses.jsonl", "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        p = subprocess.Popen([sys.executable, w.root + "/bin/miss", "hook"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env={**os.environ, "JOURNAL_CONFIG": w.root + "/journal.json"})
        p.stdin.write(json.dumps({"hook_event_name": "UserPromptSubmit", "session_id": SID, "transcript_path": w.path(), "prompt": "miss: mine", "prompt_id": "p"}))
        p.stdin.close()
        time.sleep(1)
        check("a hook waits for another session's write", (p.poll(), os.path.getsize(w.root + "/state/misses.jsonl")), (None, 0))
        f.write(json.dumps({"event": "miss", "id": "m1", "at": "2026-01-01T10:00:00.000Z", "session": OTHER, "by": "owner", "text": "theirs"}) + "\n")
    p.wait(10)
    check("and takes the next id", [l.split()[0] + " " + l.split()[-1] for l in w.call("list", "--all")[1].splitlines()], ["m1 theirs", "m2 mine"])

    limit = json.load(open(os.path.join(CONF, "journal.json")))["miss"]["recall_chars"]
    w = World(tmp, "long list")
    for i in range(12):
        w.hook("UserPromptSubmit", prompt=f"miss: n{i} " + "x" * (limit // 8), prompt_id=f"p{i}")
    rows = w.hook("SessionStart", source="compact").split("\n")[1:]
    check("a long list keeps the newest, whole", ([r.split()[3] for r in rows], len("\n".join(rows)) <= limit, {len(r.split()[-1]) for r in rows}), ([f"n{i}" for i in range(5, 12)], True, {limit // 8}))
    w.hook("UserPromptSubmit", prompt="miss: huge " + "x" * 2 * limit, prompt_id="p")
    rows = w.hook("SessionStart", source="compact").split("\n")[1:]
    check("one mark over the limit is cut, not lost", (len(rows), rows[0][:18], len(rows[0])), (1, "- m13 (open) huge ", limit))

print(f"{checks - bad} of {checks} checks pass")
sys.exit(int(bool(bad)))
