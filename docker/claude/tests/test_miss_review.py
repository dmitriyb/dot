#!/usr/bin/env python3
"""Tests of headless/.local/bin/miss-review on generated transcripts. usage: test_miss_review.py [<miss-review>]
Prints each mismatch, exit 1 on any."""
import datetime, json, os, re, shutil, subprocess, sys, tempfile, time
DOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
BIN, CONF = os.path.join(DOT, "headless", ".local", "bin"), os.path.join(DOT, "headless", ".claude", "journal")
CMD = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(BIN, "miss-review")
A, B = "aaaaaaaa-0000-4000-8000-000000000001", "bbbbbbbb-0000-4000-8000-000000000002"
bad = checks = 0


def check(name, got, want):
    global bad, checks
    checks += 1
    if got != want:
        bad += 1
        print(f"FAIL {name}\n  got  {got!r}\n  want {want!r}")


now = lambda: datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class World:
    def __init__(self, tmp, name, window=None, **excerpt):
        self.root, self.n = os.path.join(tmp, name), 0
        os.makedirs(self.root + "/bin")
        for f in ("journal", "progress", "mandate", "miss"):
            shutil.copy(os.path.join(BIN, f), self.root + "/bin/" + f)
        shutil.copy(CMD, self.root + "/bin/miss-review")
        cfg = json.load(open(os.path.join(CONF, "journal.json")))
        cfg.update(transcripts=self.root + "/projects", journals=self.root + "/journal", runs=self.root + "/runs", misses=self.root + "/misses.jsonl", corrections=self.root + "/state/corrections.jsonl")
        cfg["excerpt"].update(excerpt)
        cfg["review"].update(window=window or cfg["review"]["window"], rules=[self.root + "/rules.md"])
        with open(self.root + "/rules.md", "w") as f:
            f.write("# Rules\n- Every number is read twice.\n- Steps go in order.\n")
        json.dump(cfg, open(self.root + "/journal.json", "w"))

    def line(self, sid, at, type, **k):
        """`at` is day and time of January 2026, like 02T10:00."""
        self.n += 1
        folder = f"{self.root}/projects/{'-work-alpha' if sid == A else '-work-beta'}"
        os.makedirs(folder, exist_ok=True)
        with open(f"{folder}/{sid}.jsonl", "a") as f:
            f.write(json.dumps({"type": type, "uuid": f"u{self.n}", "timestamp": f"2026-01-{at}:00.000Z", **k}) + "\n")

    def owner(self, sid, at, text="go on"):
        self.line(sid, at, "user", message={"content": text}, origin={"kind": "human"})

    def says(self, sid, at, text):
        self.line(sid, at, "assistant", message={"id": f"m{self.n}", "content": [{"type": "text", "text": text}]})

    def bash(self, sid, at, output, error=False):
        self.line(sid, at, "assistant", message={"id": f"m{self.n}", "content": [{"type": "tool_use", "id": f"t{self.n}", "name": "Bash", "input": {"command": "./check"}}]})
        self.line(sid, at, "user", message={"content": [{"type": "tool_result", "tool_use_id": f"t{self.n - 1}", "is_error": error, "content": output}]})

    def turn(self, sid, at, tokens):
        self.line(sid, at, "assistant", message={"id": f"m{self.n}", "content": [], "usage": {"output_tokens": tokens}})
        self.line(sid, at, "system", subtype="turn_duration", durationMs=1)

    def mark(self, sort, id, at, made=None, by="owner", sid=A, state="explained", text="", **k):
        with open(self.root + "/misses.jsonl", "a") as f:
            f.write(json.dumps({"event": sort, "id": id, "at": at, "session": A, "by": by, "text": text or f"text of {id}"}) + "\n")
            if state != "open":
                f.write(json.dumps({"event": state, "id": id, "at": at, "where": [sid, made or at], **k}) + "\n")

    def miss(self, id, at, sort="miss", made=None, **k):
        self.mark(sort, id, f"2026-01-{at}:00.000Z", made and f"2026-01-{made}:00.000Z", **k)

    def good(self, id, at, **k):
        self.miss(id, at, "good", **k)

    def log(self, at, event, **k):
        """An event of the past, on the day and time `at` of January."""
        os.makedirs(self.root + "/state", exist_ok=True)
        with open(self.root + "/state/corrections.jsonl", "a") as f:
            f.write(json.dumps({"at": f"2026-01-{at}:00.000Z", "event": event, **k}) + "\n")

    def was(self, id, group, *steps):
        """A correction of the past: (state, day and time)..."""
        for state, at in steps:
            self.log(at, "fix", kind=group, state=state, **({"when": f"w {id}", "text": f"text of {id}", "breaks": []} if state == "proposed" else {"id": id}))

    def writes(self, type, text, sid=A, **k):
        """Someone writes now, after everything recorded so far."""
        self.n += 1
        time.sleep(0.002)
        with open(f"{self.root}/projects/{'-work-alpha' if sid == A else '-work-beta'}/{sid}.jsonl", "a") as f:
            f.write(json.dumps({"type": type, "uuid": f"u{self.n}", "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"), "message": {"content": text}, **k}) + "\n")
        time.sleep(0.002)

    def replies(self, text, sid=A, **k):
        self.writes("user", text, sid, **{"origin": {"kind": "human"}, **k})

    def shows(self, text):
        self.writes("assistant", [{"type": "text", "text": text}])

    def then(self):
        return self.call("table")[1].splitlines()[-1]

    def table(self):
        """{list: (number, what is in it)} without the empty ones."""
        rows = [[c.strip() for c in l.strip("|").split("|")] for l in self.call("table")[1].splitlines() if l.startswith("|")][2:]
        return {r[3].strip("`").split()[1]: r[2] for r in rows if (r[1] != "0") and int(r[1]) == len(r[2].split()) or r[1] != "0" and "wrong count"}

    def card(self, when="w", do="a hook", instead="by hand", form="rule", where="f", rule="", **k):
        return f"I offer:\n> **When** {when}, do {do}, instead of {instead}.\n| Where | `{form}: {where}` |\n| Stood already | {rule} |"

    def offer(self, kind, show=True, **k):
        """A proposal, and the message that shows it to the owner; a field given as None is left out."""
        misses = re.findall(r"^(m\d+) by", self.call("show", kind)[1], re.M)
        o = {"form": "rule", "where": "f", "when": "w", "do": "a hook", "instead": "by hand", "rule": "", "catches": {}, "untried": "u", "breaks": [], **k}
        o.setdefault("lets", {i: "text only" for i in misses if i not in (o["catches"] or {})})
        out = self.call("fix", kind, "proposed", stdin=json.dumps({f: v for f, v in o.items() if v is not None}))
        if show and not out[0]:
            self.shows(self.card(**o))
        return out

    def call(self, *a, stdin=""):
        r = subprocess.run([sys.executable, self.root + "/bin/miss-review", *a], input=stdin, capture_output=True, text=True, env={**os.environ, "JOURNAL_CONFIG": self.root + "/journal.json", "CLAUDE_CODE_SESSION_ID": A})
        return r.returncode, (r.stdout + r.stderr).strip()

    def places(self, *a):
        return self.call("places", *(a or ("--from", "2026-01-01")))[1].splitlines()[1:]

    def answers(self, name, **given):
        """The record a workflow leaves: one answer for every place given, null for a reader that died."""
        os.makedirs(f"{self.root}/{name}")
        with open(f"{self.root}/{name}/journal.jsonl", "w") as f:
            f.write(json.dumps({"type": "launched", "inputSha256": "x"}) + "\n")
            for place, a in given.items():
                f.write(json.dumps({"type": "started", "agentId": "a" + place, "label": place}) + "\n")
                if a != "running":
                    f.write(json.dumps({"type": "result", "agentId": "a" + place, "result": a}) + "\n")
        return f"{self.root}/{name}"


with tempfile.TemporaryDirectory() as tmp:
    w = World(tmp, "places")
    w.owner(A, "02T10:00"), w.bash(A, "02T10:01", "acceptance: FAIL"), w.says(A, "02T10:02", "It failed."), w.turn(A, "02T10:03", 5_000_000)
    w.owner(A, "02T15:00"), w.says(A, "02T15:01", "ok"), w.turn(A, "02T15:02", 9_000_000)
    w.owner(B, "03T09:00"), w.line(B, "03T09:10", "user", message={"content": [{"type": "text", "text": "[Request interrupted by user]"}]})
    w.bash(B, "03T09:12", "The user doesn't want to proceed with this tool use.", error=True), w.bash(B, "03T09:30", "The user doesn't want to proceed with this tool use.", error=True)
    w.turn(B, "03T09:31", 100_000), w.owner(B, "03T20:00")
    rows = w.places()
    check("places of every group by time, near ones once", rows, [
        "2026-01-02 10:03 aaaaaaaa stopped after a failure: SILENT 4h57m, nothing running, last seen FAIL: acceptance", "2026-01-02 15:02 aaaaaaaa expensive turn: 9.0M tokens in the turn that ended here",
        "2026-01-03 09:10 bbbbbbbb owner stepped in: interrupt", "2026-01-03 09:30 bbbbbbbb owner stepped in: Bash refused by owner"])
    check("a project limits the places", [r.split()[2] for r in w.places("--from", "2026-01-01", "beta")], ["bbbbbbbb"] * 2)
    check("so does a session", {r.split()[2] for r in w.places("--from", "2026-01-01", "aaaa")}, {"aaaaaaaa"})
    check("and a period", [r.split()[2] for r in w.places("--from", "2026-01-01", "--to", "2026-01-03")], ["aaaaaaaa"] * 2)
    check("names and dates come in any order", w.places("beta", "--from", "2026-01-01"), w.places("--from", "2026-01-01", "beta"))
    check("an unknown name is refused", w.call("places", "gamma"), (1, "miss-review: no session or project gamma"))
    check("an old period is not read by default", w.places("beta"), [])
    w = World(tmp, "many")
    for d in range(2, 28):
        w.owner(A, f"{d:02d}T10:00"), w.bash(A, f"{d:02d}T10:01", "acceptance: FAIL"), w.owner(A, f"{d:02d}T15:00"), w.turn(A, f"{d:02d}T18:00", d * 1_000_000)
    rows = w.places()
    check("no place is left out, but only the dearest turns are places", [sum(g in r for r in rows) for g in ("stopped after", "expensive")], [26, 3])
    check("the dearest", [r.split()[0] for r in rows if "expensive" in r], ["2026-01-25", "2026-01-26", "2026-01-27"])

    w = World(tmp, "same time")
    for sid in (A, B):
        w.owner(sid, "02T10:00"), w.line(sid, "02T10:05", "user", message={"content": [{"type": "text", "text": "[Request interrupted by user]"}]})
    check("two sessions at one time are two places", sorted(r.split()[2] for r in w.places()), ["aaaaaaaa", "bbbbbbbb"])

    w = World(tmp, "marks")
    w.owner(A, "02T10:00")
    w.miss("m1", "03T10:00", made="02T10:30", quote="q1", when="w1", cause="c1", affected="a1", check="k1", excerpt="[t] OWNER: hello\n"), w.miss("m2", "04T10:00", state="open"), w.miss("m3", "04T10:00", state="withdrawn"), w.miss("m4", "06T11:30", state="disputed", dispute="d4")
    w.good("g1", "05T10:00", sid=B, made="05T09:00", quote="q", when="s", method="m", instead="i"), w.good("g2", "05T10:00", state="withdrawn"), w.good("g3", "05T10:00", state="disputed", dispute="d")
    check("before a review", (w.then(), w.table()), ("No review is open: miss-review start", {"new": "m1 m2 m4 g1", "unsorted": "m1 m2 m4 g1"}))
    check("a mark is shown where it was made, with its finding", w.call("show", "m1")[1].splitlines(), [f"m1 by owner, explained, new, unsorted, 2026-01-02 10:30 {A}: text of m1", "  quote: q1", "  when: w1", "  cause: c1", "  affected: a1", "  check: k1"])
    check("a list opens as its marks, one unexplained, one disputed, one of praise", w.call("show", "unsorted")[1].splitlines()[6:], [f"m2 by owner, open, new, unsorted, 2026-01-04 10:00 {A}: text of m2", f"m4 by owner, disputed, new, unsorted, 2026-01-06 11:30 {A}: text of m4", "  dispute: d4",
          f"g1 by owner, explained, new, unsorted, 2026-01-05 09:00 {B}: text of g1", "  quote: q", "  when: s", "  method: m", "  instead: i"])
    check("an empty list", w.call("show", "groups"), (0, "none"))
    for name in ("m3", "g2", "g3", "c1", "guesses"):
        check(f"nothing to show: {name}", w.call("show", name), (1, f"miss-review: no list, mark, group or correction {name}"))
    check("the conversation kept with a mark outlives the transcript", w.call("read", "m1"), (0, "[t] OWNER: hello"))
    check("nothing is kept for an unexplained one", w.call("read", "m2"), (1, "miss-review: m2 was not explained, nothing is kept"))
    check("an unknown one", w.call("read", "m9"), (1, "miss-review: m9 is no mark"))
    check("a group needs known marks", w.call("kind", "guesses", "m1", "m9"), (1, "miss-review: no mark m9, or it was withdrawn"))
    check("and none withdrawn or disputed praise", [w.call(*c)[0] for c in (("kind", "guesses", "m3"), ("kind", "guesses", "g2"), ("kind", "guesses", "g3"), ("single", "m3"))], [1] * 4)
    for name in ("Two words", "m1", "c2", "singles", "successes"):
        check(f"no name of a group: {name}", w.call("kind", name, "m1"), (1, "miss-review: a group is named like reports-unchecked, and not like a mark, a correction or a list"))
    for a in ((), ("done", "x"), ("cut",), ("check", "x"), ("read",), ("kind", "x"), ("single",), ("close", "m1"), ("caused", "c1", "m1", "how"), ("caused", "c1", "m1", " ", "words"), ("fix", "x"), ("fix", "guesses", "off"), ("fix", "guesses", "proposed", "a"), ("fix", "guesses", "perfect", "a"), ("places", "--from"), ("places", "-x"), ("show",), ("next", "a", "b"), ("start", "x"), ("table", "x"), ("list",)):
        code, out = w.call(*a)
        check(f"usage for {a}", (code, out.startswith("The review of marked mistakes and methods")), (1, True))

    w = World(tmp, "the path")
    w.owner(A, "02T10:00", "words from before the review"), w.owner(B, "02T10:00")
    for n, sid in enumerate((A, B, A, B, B, A), 1):
        w.miss(f"m{n}", f"03T1{n}:00", made=f"02T1{n}:00", sid=sid, when=f"w{n}")
    w.good("g1", "04T10:00", sid=B, made="04T09:00")
    check("nothing is gone through, closed or ended without a review", [w.call(*a) for a in (("next",), ("done",), ("close", "m1", "words from before the review"))], [(1, "miss-review: No review is open: miss-review start")] * 3)
    code, out = w.call("start")
    sort = "Next: put m1 m2 m3 m4 m5 m6 g1 into groups or leave them single, then miss-review table"
    check("a review starts with the numbers and the marks to sort", (code, out.splitlines()[0].split(", ")[1], out.splitlines()[-1], "KNOWN GROUPS: none" in out, "SINGLES FROM BEFORE: none" in out, out.count(" unsorted, 2026")), (0, "the last one ended never", sort, True, True, 7))
    check("unsorted marks hold it", [w.call(*a) for a in (("next",), ("done",))], [(1, "miss-review: " + sort)] * 2)
    check("groups", [w.call("kind", *a) for a in (("slow", "m5"), ("guesses", "m1", "m2"), ("guesses", "g1"), ("slow", "m3"), ("lost", "m4"))][2:], [(0, "guesses: m1 m2 g1"), (0, "slow: m3 m5"), (0, "lost: m4")])
    check("and a single", w.call("single", "m6"), (0, "single: m6"))
    check("every mark stands in one place of the table", w.table(), {"new": "m1 m2 m3 m4 m5 m6 g1", "in-groups": "m1 m2 m3 m5 g1", "singles": "m4 m6", "groups": "guesses slow"})
    lines = len(open(w.root + "/state/corrections.jsonl").readlines())
    check("a mark already there is not put there again", (w.call("kind", "guesses", "m1"), len(open(w.root + "/state/corrections.jsonl").readlines())), ((0, "guesses: m1 m2 g1"), lines))
    check("groups to go through hold the end of the review", w.call("done"), (1, "miss-review: Next: miss-review next, 2 to go through: guesses slow"))
    check("the largest group comes first", w.then(), "Next: miss-review next, 2 to go through: guesses slow")
    check("a correction waits for its group", w.offer("guesses"), (1, "miss-review: guesses is not the group under discussion; Next: miss-review next, 2 to go through: guesses slow"))
    code, out = w.call("next")
    check("a group with all it has", (code, [l for l in out.splitlines() if l and not l.startswith("  ")][:8]), (0, ["GROUP guesses: 3 marks, 3 not reviewed yet, seen in 2 sessions", "NOT REVIEWED YET", *(f"{i} by owner, explained, new, group guesses, {at} {s}: text of {i}" for i, at, s in (("m1", "2026-01-02 11:00", A), ("m2", "2026-01-02 12:00", B), ("g1", "2026-01-04 09:00", B))),
          "CORRECTIONS SO FAR: none", "SUCCESSES: 1 marked by the owner, 0 of 0 steps right the first time and within their cost, 0 of 0 accepted runs without the owner stepping in", f"g1 by owner, explained, new, group guesses, 2026-01-04 09:00 {B}: text of g1"]))
    check("it stays until it has an outcome", (w.call("next")[1].splitlines()[0], w.call("next", "slow"), w.call("done")[0], w.offer("slow")[0], w.then()), ("GROUP guesses: 3 marks, 3 not reviewed yet, seen in 2 sessions",
          (1, "miss-review: guesses has no outcome yet; record what the owner said, or put it off with the owner's words"), 1, 1, "Next: the group guesses is under discussion and has no outcome; miss-review next shows it again"))
    w.replies("yes")
    check("an outcome needs a proposal", w.call("fix", "guesses", "agreed", "yes"), (1, "miss-review: nothing was proposed for guesses in this discussion"))
    needs = "miss-review: the object needs form, where, when, do, instead, untried, all non-empty, rule, the lists by mark catches and lets, and the list breaks"
    for name, k in {"no situation": {"when": " "}, "no change": {"do": None}, "nothing said of where it is untried": {"untried": None}, "no usual way": {"instead": ""}, "a number": {"when": 1}, "no place": {"where": ""}, "no word on the rules": {"rule": None}, "a rule that is no text": {"rule": 1}, "catches in words": {"catches": "all", "lets": {}}, "a mark let through without a reason": {"lets": {"m1": "", "m2": "x"}}, "not held against anything": {"breaks": None}, "breaks in words": {"breaks": "none"}, "one more field": {"x": "y"}, "empty words of the owner": {"owner": " "}}.items():
        check(f"a proposal with {name}", w.offer("guesses", **k), (1, needs))
    check("a proposal that is a list", w.call("fix", "guesses", "proposed", stdin="[]"), (1, needs))
    check("a proposal that is not JSON", w.call("fix", "guesses", "proposed", stdin="x")[1].startswith("miss-review: not a JSON object"), True)
    both = {"m1": "the hook sees it", "m2": "so here"}
    for name, k, want in (("an unknown form", {"form": "hope"}, "a form is one of script, process, rule, remove, watch"), ("a mark left out", {"lets": {"m1": "x"}}, "each miss stands once, in catches or in lets: m1 m2"), ("a mark on both sides", {"form": "script", "catches": both, "lets": {"m1": "x"}}, "each miss stands once, in catches or in lets: m1 m2"),
                          ("a method among them", {"lets": {"m1": "x", "m2": "x", "g1": "x"}}, "each miss stands once, in catches or in lets: m1 m2"), ("a rule nobody wrote", {"rule": "Every number is read three times."}, "that rule does not stand in the owner's rules; copy the line, or a part of it that is long enough"),
                          ("new words for a rule that was broken", {"rule": "Every number is  read twice."}, "that rule already stood and was broken, so another wording is no correction. Offer a script or a process that would have caught it, or remove or watch it"), ("a removal of nothing", {"form": "remove"}, "name the rule that goes"),
                          ("a script that catches none", {"form": "script"}, "it would have stopped none of these mistakes by itself, so it is no correction for this group"), ("a process that catches none", {"form": "process", "rule": "Steps go in order."}, "it would have stopped none of these mistakes by itself, so it is no correction for this group"),
                          *((f"a {f} that catches", {"form": f, "catches": {"m1": "x"}, "rule": r}, "a text or a count stops nothing by itself; its marks stand in lets") for f, r in (("rule", ""), ("watch", ""), ("remove", "Steps go in order.")))):
        check(f"no correction: {name}", w.offer("guesses", **k), (1, "miss-review: " + want))
    seen = w.offer("guesses", show=False, form="script", rule="number is read twice", catches={"m1": "the hook sees it"}, lets={"m2": "no hook there"}, breaks=["g1"])[1].splitlines()
    check("a proposal shows what holds it and what it catches", (seen[0].split(", proposed ")[0], seen[1:]), ("c1 for guesses", ["  when: w", "  do: a hook", "  instead of: by hand", "  where: script: f", "  held by: a script", "  the rule that stood already: number is read twice", "  catches by itself: m1, the hook sees it", "  does not catch: m2, no hook there", "  untried: u", "  answers: m1 m2 g1", "  would break: g1"]))
    early = lambda out: (out[0], out[1].split(" after ")[0], out[1].split("; ")[-1])
    no = (1, "miss-review: the owner did not write that in this session", "copy a whole message, or at least 12 characters of one")
    unseen = lambda do="a hook", rule=" | number is read twice", form="script": (1, f"miss-review: the reply they answered does not hold this correction word for word: w | {do} | by hand | {form}: f{rule}. If it held another wording that they agreed to, record that one, and do not ask again. If it held none, their words were to something else: show this one")
    whole = lambda out: (out[0], out[1].split(" after ")[0], out[1].split("; ")[-1])
    none = (1, "miss-review: the owner did not write that in this session", "copy a whole message")
    check("a yes to what was never shown", w.call("fix", "guesses", "agreed", "yes"), unseen())
    script = {"form": "script", "rule": "number is read twice"}
    for field in ("when", "do", "instead", "where", "form", "rule"):
        w.shows(w.card(**{**script, field: "else"}) + " Now, which one?"), w.replies("yes")
        check(f"to one with another {field}", w.call("fix", "guesses", "agreed", "yes"), unseen())
    w.replies(w.card(**script)), w.shows("Yes?"), w.replies("yes")
    check("in the owner's own words only", w.call("fix", "guesses", "agreed", "yes"), unseen())
    w.shows(w.card(**script))
    check("or shown only afterwards", w.call("fix", "guesses", "agreed", "yes"), unseen())
    w.replies("No, that is wrong"), w.shows("Then I drop it. May I read the test first?"), w.replies("yes")
    check("a yes to a later question", w.call("fix", "guesses", "agreed", "yes"), unseen())
    w.shows(w.card(**script)), w.replies("I do not agree to this text")
    check("a part that leaves out the not", whole(w.call("fix", "guesses", "agreed", "agree to this text")), none)
    w.says(A, "02T10:01", "x"), w.replies("Yes, but only for reports that leave this machine"), w.replies("said in the other session", sid=B), w.replies("another agent agrees with it", origin={"kind": "peer"}), w.replies(" ")
    for name, words in (("invented", "yes, for everything"), ("a few letters of a message", "Yes"), ("said elsewhere", "said in the other session"), ("another agent's", "another agent agrees with it"), ("empty", " ")):
        check(f"no words of the owner: {name}", whole(w.call("fix", "guesses", "agreed", words)), none)
    check("a reworked proposal follows the first", "  came after: c1" in w.offer("guesses", do="a check", show=False)[1].splitlines(), True)
    check("and the answer to the first is none to it", w.call("fix", "guesses", "agreed", "Yes, but only for reports that leave this machine"), unseen("a check", "", "rule"))
    w.shows(w.card(do="a check of all")), w.replies("miss: and this again is wrong\ngood: да")
    marked = (1, "miss-review: with these words the owner marked a mistake; they are no answer")
    check("a mistake the owner marked is no answer", [w.call("fix", "guesses", how, words) for how, words in (("agreed", "miss: and this again is wrong\ngood: да"), ("declined", "and this again is wrong"), ("later", "and this again is wrong"))], [marked] * 3)
    for id, text in (("m9", "отложил задачи"), ("m10", "нет"), ("g9", "да")):
        w.mark(id[0] == "g" and "good" or "miss", id, now(), text=text), w.mark("withdrawn", id, now(), state="open")
    w.shows(w.card(do="a check of all")), w.replies("<bash-input>ls</bash-input>"), w.shows("Noted."), w.replies("hm"), w.replies("да"), w.replies("and go on"), w.replies("<bash-input>ls</bash-input>"), w.shows("Then I record it.")
    check("one yes is enough, though the text was recorded after it", w.offer("guesses", do="a check of all", show=False)[0], 0)
    code, out = w.call("fix", "guesses", "agreed", "да")
    check("a short answer counts as a whole message", (code, out.splitlines()[:4], out.splitlines()[3].startswith("c3 for guesses, proposed ") and ", agreed " in out, out.splitlines()[-1]), (0, ["Right after these words the owner wrote: and go on", "If that takes them back, miss-review fix <group> off with it.", "", out.splitlines()[3]], True, "Next: miss-review next, 1 to go through: slow"))
    check("the marks are reviewed, the correction waits for its switch", w.table(), {"new": "m3 m4 m5 m6", "in-groups": "m3 m5", "singles": "m4 m6", "groups": "slow", "agreed": "c3"})
    check("reviewed ones can still be read", w.call("show", "reviewed")[1].count("group guesses"), 3)
    w.call("next"), w.replies("not today")
    check("a group is put off with the owner's words", (early(w.call("fix", "slow", "later", "not now")), w.call("fix", "slow", "later", "not today")), (no, (0, "slow: put off\nNext: show the owner the singles, miss-review show singles, then miss-review done")))
    check("and does not come again in this review", (w.table(), w.call("next")[1]), ({"new": "m3 m4 m5 m6", "singles": "m4 m6", "later": "m3 m5", "agreed": "c3"}, "Next: show the owner the singles, miss-review show singles, then miss-review done"))
    check("a mark joined with it brings it back", (w.call("kind", "slow", "m6"), w.table()["groups"]), ((0, "slow: m3 m5 m6"), "slow"))
    w.call("next"), w.offer("slow"), w.replies("no, leave it")
    check("declined is an outcome too", (w.call("fix", "slow", "declined", "no, leave it")[0], w.table()), (0, {"new": "m4", "singles": "m4", "agreed": "c3"}))
    w.replies("fixed in the code, forget it"), w.call("start")
    check("a mark corrected in place is closed with the owner's words", (early(w.call("close", "m4", "words from before the review")), w.call("close", "m4", "fixed in the code"), w.table()), (no, (0, "closed: m4"), {"agreed": "c3"}))
    code, out = w.call("done")
    check("the review ends with the work it leaves", (code, out.splitlines()[:4], out.count(" for "), w.then()), (0, ["the review is closed; marks made from now on are new in the next one", "", "WORK IT LEAVES, each a task of its own that begins on the owner's go", out.splitlines()[3]], 1, "No review is open: miss-review start"))
    check("which is what was agreed and does not run yet", out.splitlines()[3].startswith("c3 for guesses, proposed "), True)
    check("nothing goes on without a review, though nothing is left to sort", [w.call(a) for a in ("next", "done")], [(1, "miss-review: No review is open: miss-review start")] * 2)
    check("nothing of it comes up again", (w.call("start")[1].splitlines()[-1], w.table()), ("Next: show the owner the singles, miss-review show singles, then miss-review done", {"agreed": "c3"}))
    later = lambda id, **k: w.mark("miss", id, "2099-01-01T10:00:00.000Z", "2099-01-01T09:00:00.000Z", **k)
    later("m7"), w.call("kind", "slow", "m7")
    check("a new mark opens its group again, with its history", (w.table(), "REVIEWED BEFORE" in w.call("next")[1], ", declined " in w.call("next")[1]), ({"new": "m7", "in-groups": "m7", "groups": "slow", "agreed": "c3"}, True, True))

    w = World(tmp, "one case")
    w.owner(A, "02T10:00", "make it a rule, as I said long ago")
    w.miss("m1", "03T10:00", made="02T10:30"), w.miss("m2", "03T11:00", made="02T10:40"), w.miss("m3", "07T10:00", made="07T09:00", sid=B, state="disputed"), w.miss("m4", "07T10:00", sid=B, state="open"), w.miss("m5", "07T10:00", made="07T09:00", sid=B)
    w.call("start"), w.call("kind", "guesses", "m1", "m2", "m3", "m4"), w.call("kind", "slow", "m5")
    check("marks of one session are examples, and no disputed, unexplained or other mark counts", w.table(), {"new": "m1 m2 m3 m4 m5", "singles": "m1 m2 m3 m4 m5"})
    check("such a group is opened by name only", (w.call("next")[1].startswith("Next: show the owner the singles"), w.call("next", "nothing"), w.call("next", "guesses")[1].splitlines()[0]), (True, (1, "miss-review: no group nothing"), "GROUP guesses: 4 marks, 4 not reviewed yet, seen in 1 session"))
    check("and holds the review like any other", w.call("done"), (1, "miss-review: Next: the group guesses is under discussion and has no outcome; miss-review next shows it again"))
    check("and gets no proposal", w.offer("guesses"), (1, "miss-review: guesses was seen in 1 of the 2 sessions a proposal needs; it stays an example unless the owner asks for a rule"))
    check("words from before the review do not ask for one", early(w.offer("guesses", owner="make it a rule")), no)
    w.replies("that was dear, make it a rule at once")
    check("the owner's words do", "  the owner asked for it: make it a rule" in w.offer("guesses", owner="make it a rule")[1].splitlines(), True)
    w.replies("yes"), w.call("fix", "guesses", "agreed", "yes")
    w.miss("m6", "03T12:00", made="02T10:50"), w.call("kind", "guesses", "m6")
    check("a group the owner once made a rule for comes up with every new mark", w.table()["groups"], "guesses")

    w = World(tmp, "a rule that stood")
    w.owner(A, "02T10:00"), w.miss("m1", "03T10:00", made="02T10:30"), w.miss("m2", "03T11:00", made="02T10:40", sid=B)
    w.call("start"), w.call("kind", "guesses", "m1", "m2"), w.call("next")
    out = w.offer("guesses", form="watch", rule="Every number is read twice.")[1]
    check("it may be watched, and the text says that nothing holds it", ("  held by: nothing, returns are counted" in out.splitlines(), "  catches by itself: none of the marks" in out.splitlines()), (True, True))
    w.replies("yes, count them"), w.call("fix", "guesses", "agreed", "yes, count them")
    check("watching starts with the yes", w.table()["on"], "c1")
    w.call("done"), w.mark("miss", "m3", "2099-01-01T10:00:00.000Z", "2026-01-01T09:00:00.000Z"), w.mark("miss", "m4", now(), now()), w.call("start"), w.call("kind", "guesses", "m3", "m4")
    check("a return is counted from then on", (w.table()["returned"], w.table()["groups"]), ("c1", "guesses"))
    w.call("next"), w.offer("guesses", form="process", catches={"m1": "x"}, rule="Every number is read twice."), w.replies("fine, do that"), w.call("fix", "guesses", "agreed", "fine, do that")
    check("what was agreed waits", (w.table()["agreed"], "groups" in w.table()), ("c2", False))
    w.replies("no, drop that one")
    check("with two of them the command asks which", w.call("fix", "guesses", "off", "no, drop that one"), (1, "miss-review: say which one the owner means: c1 on, c2 agreed"))
    code, out = w.call("fix", "c2", "off", "no, drop that one")
    check("it can be withdrawn before it ever ran", (code, out.startswith("c2 for guesses"), "agreed" in w.table(), w.table()["groups"], w.table()["in-groups"], w.table()["on"]), (0, True, False, "guesses", "m3 m4", "c1"))
    w.replies("good morning, go on")
    check("and is not switched on without a new yes", w.call("fix", "c2", "on", "good morning, go on"), (1, "miss-review: c2 has no correction that is agreed"))
    w.replies("the watching may end"), w.call("fix", "c1", "off", "the watching may end")
    check("a watch ended in a later review leaves its marks reviewed", w.table()["in-groups"], "m3 m4")
    w.miss("m5", "05T10:00", cause="m1 had already shown it, as m99 did"), w.miss("m6", "05T10:00"), w.miss("m7", "05T10:00", cause="like m6")
    check("a mark that names those of a group is no single", w.call("single", "m5"), (1, "miss-review: m5 itself names m1 of guesses: put it there, or, if something else let it through, into a group of its own"))
    check("nor among others, and then none is put away", (w.call("single", "m6", "m5")[0], w.table()["unsorted"]), (1, "m5 m6 m7"))
    check("one that names a single is", w.call("single", "m6", "m7")[0], 0)
    check("a group of its own is allowed", w.call("kind", "elsewhere", "m5")[0], 0)
    check("the sorting shows what let the known ones through", "  m5: m1 had already shown it, as m99 did" in w.call("start")[1] or w.miss("m8", "06T10:00") or "  m5: m1 had already shown it, as m99 did" in w.call("start")[1], True)

    def opened(name, **k):
        w = World(tmp, name)
        w.owner(A, "02T10:00"), w.miss("m1", "03T10:00", made="02T10:30"), w.miss("m2", "03T11:00", made="02T10:40", sid=B), w.call("start"), w.call("kind", "guesses", "m1", "m2"), w.call("next")
        return w

    def agree(w, words, **k):
        w.offer("guesses", **k), w.replies(words)
        return w.call("fix", "guesses", "agreed", words)[0]

    fresh = lambda w, *ids, **k: [w.mark("miss", i, now(), now(), **k) for i in ids] and w.call("kind", "guesses", *ids)
    covers = lambda w, catches={}, lets={}, **k: w.call("fix", "guesses", "covers", stdin=json.dumps({"catches": catches, "lets": lets, **k}))
    both = {"m1": "x", "m2": "x"}

    w = opened("the owner's rules")
    for name, k, want in (("a line of them as a process", {"form": "process", "where": "~/x/Rules.md, the line on numbers", "catches": both}, "a line in the owner's rules is a text, whoever writes it: its form is rule, remove or watch. For a hook or a step that only guards or reads that file, put the hook or the skill in where"), ("a letter as a rule", {"form": "remove", "rule": "e"}, "that rule does not stand in the owner's rules; copy the line, or a part of it that is long enough")):
        check(f"no correction: {name}", w.offer("guesses", **k), (1, "miss-review: " + want))
    check("a whole line may be copied with its dash", w.offer("guesses", form="remove", rule="- Steps go in order.")[0], 0)

    w = opened("a watch taken back")
    agree(w, "yes, count them", form="watch"), w.replies("no, I take it back")
    check("the group comes up again in the same review", (w.call("fix", "guesses", "off", "no, I take it back")[0], w.table()["groups"], w.table()["in-groups"]), (0, "guesses", "m1 m2"))

    w = opened("a mark after the yes")
    check("nothing to cover before a yes", covers(w), (1, "miss-review: guesses has no agreed correction that waits; miss-review next"))
    agree(w, "yes, do it", form="script", catches=both)
    check("nor without a new mark", covers(w), (1, "miss-review: guesses has no marks from after the yes"))
    fresh(w, "m3")
    check("it brings the group back", (w.call("done")[0], w.table()["groups"]), (1, "guesses"))
    w.call("next")
    check("one that would not be stopped is for the owner", covers(w, lets={"m3": "x"}), (1, "miss-review: the agreed correction would not stop them, so the owner decides: miss-review next"))
    check("each stands once", covers(w), (1, "miss-review: each miss stands once, in catches or in lets: m3"))
    needs = (1, "miss-review: the object needs the lists by mark catches and lets")
    check("and is told how", [covers(w, catches={"m3": " "}), covers(w, more=1), covers(w, lets="none")], [needs] * 3)
    code, out = covers(w, catches={"m3": "the same hook"})
    check("the agreed correction takes it without a new yes", (code, "  catches by itself: m1, x; m2, x; m3, the same hook" in out.splitlines(), "  answers: m1 m2 m3" in out.splitlines(), out.splitlines()[-1], w.table()), (0, True, True, "Next: show the owner the singles, miss-review show singles, then miss-review done", {"agreed": "c1"}))
    w.replies("no, drop it all"), w.call("fix", "guesses", "off", "no, drop it all")
    check("withdrawing it brings all of them back", w.table()["in-groups"], "m1 m2 m3")

    w = opened("two on the way")
    agree(w, "yes, do it", form="script", catches=both), fresh(w, "m3"), w.call("next"), agree(w, "the better one", form="script", do="better", catches={**both, "m3": "x"})
    check("work that a later correction took over is not left", (w.table()["agreed"], w.call("done")[1].count(" for guesses")), ("c2", 1))
    w.replies("back to the first"), w.call("fix", "c2", "off", "back to the first")
    check("without the later one it waits again", (w.table()["agreed"], w.table()["in-groups"]), ("c1", "m3"))
    w.replies("it runs now"), w.call("fix", "guesses", "on", "it runs now")
    check("covering ends when it runs", covers(w, catches={"m3": "x"}), (1, "miss-review: guesses has no agreed correction that waits; miss-review next"))
    w.call("start"), w.call("next"), agree(w, "yes, count them", form="watch")
    check("watching replaces no script that runs", w.table()["on"], "c1 c3")
    fresh(w, "m4")
    check("a return under a watch is for the owner", covers(w, lets={"m4": "x"}), (1, "miss-review: guesses has a mistake that came back or was caused by its correction, and that is for the owner: miss-review next"))
    w.miss("m5", "04T10:00"), w.miss("m6", "04T10:00", cause="as in m5"), w.call("single", "m6")
    check("a single is sorted again when what it names gets a group", ("unsorted" in w.table(), w.call("kind", "guesses", "m5")[0], w.table()["unsorted"], w.call("done")[0]), (True, 0, "m6", 1))
    w.mark("miss", "m7", now(), now(), text="like m5")
    check("its own text counts as well as its cause", w.call("single", "m7")[0], 1)

    w = opened("withdrawn out of order")
    drop = lambda c, words: (w.replies(words), w.call("fix", c, "off", words)[0])[1]
    no_to = lambda words, **k: (w.call("next"), w.offer("guesses", **k), w.replies(words), w.call("fix", "guesses", "declined", words)[0])[-1]
    script = lambda *ids: {"form": "script", "catches": {i: "x" for i in ids}}
    agree(w, "yes, do it", **script("m1", "m2")), fresh(w, "m3"), no_to("no, not for that", **script("m1", "m2", "m3"))
    check("what was declined later stays so, the rest comes back", (drop("c1", "drop the first"), w.table()["in-groups"]), (0, "m1 m2"))
    w = opened("three of them")
    agree(w, "yes, do it", **script("m1", "m2")), fresh(w, "m3"), w.call("next"), agree(w, "the better one", **script("m1", "m2", "m3")), fresh(w, "m4"), no_to("no, not for that", **script("m1", "m2", "m3", "m4"))
    check("work a withdrawn one took over waits again", (drop("c2", "drop the second"), w.table()["agreed"], w.table()["in-groups"]), (0, "c1", "m3"))
    w = opened("a script and a watch")
    agree(w, "yes, do it", **script("m1", "m2")), fresh(w, "m3"), w.call("next"), agree(w, "yes, count them", form="watch"), drop("c1", "drop the script")
    check("what the watch covers stays reviewed", "in-groups" in w.table(), False)
    check("until it is taken back too", (drop("c2", "and the counting"), w.table()["in-groups"]), (0, "m1 m2 m3"))
    w.replies("good morning all")
    check("then nothing of it can be switched on", w.call("fix", "guesses", "on", "good morning all")[0], 1)
    w = opened("an earlier script starts under a watch")
    agree(w, "yes, do it", **script("m1", "m2")), fresh(w, "m3"), w.call("next"), agree(w, "yes, count them", form="watch"), w.replies("the script runs now"), w.call("fix", "c1", "on", "the script runs now")
    check("the later watch counts on", w.table()["on"], "c1 c2")
    w = opened("two watches")
    agree(w, "yes, count them", form="watch"), w.call("done"), w.call("start"), fresh(w, "m3"), w.call("next"), agree(w, "count anew", form="watch", do="count more"), drop("c2", "leave the first")
    check("the first watch counts on", (w.table()["on"], w.table()["returned"], w.table()["in-groups"]), ("c1", "c1", "m3"))
    w = opened("two ways to go on")
    agree(w, "yes, do it", **script("m1", "m2")), w.replies("it runs now"), w.call("fix", "guesses", "on", "it runs now"), w.replies("and off again"), w.call("fix", "guesses", "off", "and off again"), fresh(w, "m3"), w.call("next"), agree(w, "the better one", **script("m1", "m2", "m3")), w.replies("switch it on now")
    check("switching on asks which one as well", w.call("fix", "guesses", "on", "switch it on now"), (1, "miss-review: say which one the owner means: c1 off, c2 agreed"))
    w.log("05T10:00", "kind", kind="other", misses=["m1", "m2"]), w.was("c3", "other", ("proposed", "05T10:00"), ("agreed", "05T10:01"))
    check("every piece of work is left at the end", [l.split(",")[0] for l in w.call("done")[1].splitlines() if " for " in l], ["c2 for guesses", "c3 for other"])

    w = opened("words of consent")
    w.offer("guesses", when="any **count** is\n> given", do="open `it`")
    w.replies("Yes, agreed. miss: you asked me twice\nmiss: and the table was too long")
    check("a yes copied with the marks below it is one", w.call("fix", "guesses", "agreed", "Yes, agreed. miss: you asked me twice\nmiss: and the table was too long")[0], 0)
    w = opened("taken back at once")
    w.offer("guesses"), w.replies("yes, do it"), w.replies("no wait, I take that back"), w.call("fix", "guesses", "agreed", "yes, do it")
    check("the words the command shows are enough to take it back", (w.call("fix", "guesses", "off", "no wait, I take that back")[0], w.table()), (0, {"new": "m1 m2", "in-groups": "m1 m2", "groups": "guesses"}))
    w = opened("a mark between the offer and the yes")
    w.offer("guesses", **script("m1", "m2")), w.replies("yes, do it"), fresh(w, "m3"), w.call("fix", "guesses", "agreed", "yes, do it")
    check("the yes does not cover it", (w.table()["in-groups"], covers(w, catches={"m3": "x"})[0], "in-groups" in w.table()), ("m3", 0, False))
    w = opened("a mark between the offer and the no")
    w.offer("guesses"), w.replies("no, leave it"), fresh(w, "m3"), w.call("fix", "guesses", "declined", "no, leave it")
    check("nor does the no, though such a group waits for more cases", w.table(), {"new": "m3", "in-groups": "m3", "groups": "guesses"})
    w = opened("a group without marks")
    agree(w, "yes, do it", **script("m1", "m2")), w.call("kind", "other", "m1", "m2"), w.replies("it runs now")
    check("its correction can still be switched on", (w.call("fix", "c1", "on", "it runs now")[0], w.table()["on"]), (0, "c1"))
    w.mark("miss", "m5", now(), now()), w.call("kind", "slow", "m5"), w.replies("the hook made it wait")
    check("a mistake it caused brings it up", (w.call("caused", "c1", "m5", "it waited", "the hook made it wait")[0], w.table()["groups"]), (0, "other guesses"))
    w.replies("switch it off now")
    check("and off", (w.call("fix", "guesses", "off", "switch it off now")[0], "on" in w.table()), (0, False))

    w = opened("a date without a question")
    agree(w, "yes, do it", **script("m1", "m2"))
    check("what was agreed gets its date without new words", (w.call("fix", "guesses", "on")[0], w.table()["on"]), (0, "c1"))
    w.replies("switch it off now"), w.call("fix", "guesses", "off", "switch it off now")
    check("what the owner switched off does not", (w.call("fix", "guesses", "on"), "on" in w.table()), ((1, "miss-review: c1 was switched off on the owner's word, and comes back only on their word"), False))
    check("nor is anything switched off without them", w.call("fix", "guesses", "off")[1].startswith("The review of marked mistakes"), True)

    w = opened("a word that is no mark")
    w.shows(w.card(when="any\n> `count` is **given**")), w.replies("good"), w.offer("guesses", when="any count is given", show=False)
    check("good alone is an answer, and marks of emphasis do not count", w.call("fix", "guesses", "agreed", "good")[0], 0)
    w = World(tmp, "shown too early")
    w.owner(A, "02T10:00"), w.miss("m1", "03T10:00", made="02T10:30"), w.miss("m2", "03T11:00", made="02T10:40", sid=B), w.call("start"), w.call("kind", "guesses", "m1", "m2"), w.shows(w.card()), w.call("next"), w.replies("yes, go on"), w.offer("guesses", show=False)
    check("a text from before the group was opened is not what they answered", w.call("fix", "guesses", "agreed", "yes, go on"), unseen(rule="", form="rule"))

    w = opened("a rule in a mark")
    w.miss("m9", "04T10:00"), w.call("kind", "alone", "m9"), w.replies("no, not that"), w.offer("guesses"), w.call("fix", "guesses", "declined", "no, not that"), w.replies("miss: again, make it a rule at once"), w.call("next", "alone")
    check("a mark may ask for a rule", w.offer("alone", owner="make it a rule at once")[0], 0)
    w.replies("Yes, do it.\ngood: this way of showing it")
    check("a yes with a mark below it is one", w.call("fix", "alone", "agreed", "Yes, do it.")[0], 0)

    w = World(tmp, "an open discussion of the old version")
    w.owner(A, "02T10:00"), w.miss("m1", "03T10:00"), w.miss("m2", "03T10:00", sid=B), w.log("04T10:00", "review", session=A), w.log("04T10:00", "kind", kind="guesses", misses=["m1", "m2"]), w.log("04T10:01", "shown", kind="guesses"), w.was("c1", "guesses", ("proposed", "04T10:02")), w.replies("yes, do it")
    check("its proposal is made again", w.call("fix", "guesses", "agreed", "yes, do it"), (1, "miss-review: nothing was proposed for guesses in this discussion in the present form; propose it again"))

    w = World(tmp, "find")
    w.owner(A, "02T10:00", "is it all checked"), w.says(A, "02T10:01", "All rules\nare CHECKED now"), w.says(B, "03T10:00", "checked in part"), w.bash(B, "03T10:01", "checked")
    span = ("--from", "2026-01-01")
    check("what the assistant said, and only that", w.call("find", "rules are checked|in part", *span), (0, "FOUND: 2\n2026-01-02 10:01 aaaaaaaa All rules are CHECKED now\n2026-01-03 10:00 bbbbbbbb checked in part"))
    check("in a project or a period", [w.call("find", "checked", *span, *a)[1].splitlines()[0] for a in (("beta",), ("aaaa",), ("--to", "2026-01-02"))], ["FOUND: 1", "FOUND: 1", "FOUND: 0"])
    check("a pattern that is none", w.call("find", "(", *span)[1].startswith("miss-review: not a regular expression"), True)

    w = World(tmp, "from before")
    w.owner(A, "02T10:00"), w.miss("m1", "02T11:00", made="02T10:30"), w.miss("m2", "02T11:00", made="02T10:30", sid=B), w.miss("m3", "02T12:00"), w.miss("m4", "12T12:00", sid=B)
    w.log("05T10:00", "kind", kind="guesses", misses=["m1", "m2"]), w.log("05T10:01", "fix", kind="guesses", state="proposed", text="an old one"), w.log("05T10:02", "kind", kind="slow", misses=["m3"]), w.log("05T10:03", "fix", kind="slow", state="proposed", text="another"), w.log("06T10:00", "done")
    check("a log of the first version is read as it is", w.table(), {"new": "m4", "left": "m1 m2 m3", "unsorted": "m4", "in-groups": "m1 m2", "singles": "m3", "groups": "guesses"})
    check("its corrections are proposals without an outcome", (w.call("show", "c1")[1].splitlines(), w.call("show", "c2")[1].splitlines()[1:]), (["c1 for guesses, proposed 2026-01-05 10:01: an old one", "  answers: m1 m2"], ["  answers: m3"]))
    out = w.call("start")[1]
    check("the sorting shows the known groups", out.split("KNOWN GROUPS\n")[1].splitlines()[:5], ["guesses", "  m1: text of m1", "  m2: text of m2", "slow", "  m3: text of m3"])
    w.call("next"), w.call("single", "m4"), w.call("next"), w.replies("yes")
    check("an old proposal is not agreed to without being offered again", w.call("fix", "guesses", "agreed", "yes")[0], 1)
    check("the last review's end is where places start", w.call("places", "--to", "2026-01-31")[0], 0)
    w.call("done"), w.log("07T10:00", "single", marks=["m4"])
    check("singles from before are shown for comparison", ("m5" in w.call("table")[1], w.miss("m5", "20T10:00"), "SINGLES FROM BEFORE\n  m4: text of m4" in w.call("start")[1]), (False, None, True))

    w = World(tmp, "what came of it")
    for at in ("01T10:00", "01T12:00", "02T11:00", "03T10:00", "04T10:00", "05T09:00", "06T10:00", "06T11:00", "06T12:00", "06T13:00"):
        w.owner(A, at)
    w.miss("m1", "03T10:00", made="02T10:30"), w.miss("m2", "04T10:00", sid=B), w.miss("m3", "04T10:00", made="01T10:20", by="agent"), w.good("g1", "03T10:00", made="02T09:00"), w.good("g2", "03T10:00", made="02T10:00", sid=B)
    w.log("04T11:00", "kind", kind="guesses", misses=["m1", "m2", "m3"]), w.log("04T11:00", "kind", kind="twice", misses=["g1", "g2"])
    w.was("c1", "guesses", ("proposed", "04T12:00"), ("agreed", "04T13:00"), ("on", "05T00:00"))
    check("on, with too few messages to hold", (w.table(), w.call("show", "c1")[1].splitlines()[1:]), ({"new": "g1 g2", "in-groups": "g1 g2", "groups": "twice", "on": "c1"}, ["  answers: m1 m2 m3", "  without a return: 5 of 200 messages of the owner", "  owner's marks per 100 messages: before 66.7 (2 in 3 messages), after 0.0 (0 in 5 messages)"]))
    w.miss("m4", "06T10:30", made="06T10:20", by="agent"), w.miss("m5", "06T10:30", made="04T20:00", sid=B), w.good("g3", "06T12:00", made="06T11:00"), w.call("kind", "guesses", "m4", "m5", "g3")
    check("a mistake made after the switch is a return, one only marked after it or a method is not", (w.table()["returned"], w.table()["groups"], w.call("show", "c1")[1].splitlines()[2]), ("c1", "guesses twice", "  the mistake came back: m4"))
    w.was("c2", "guesses", ("proposed", "06T11:00"), ("agreed", "06T11:10"), ("on", "06T11:30"))
    check("the next one takes over, and the return stays with the old", (w.table()["on"], "returned" in w.table(), [w.call("show", c)[1].splitlines()[0].split(": ")[0].split(", ")[-1] for c in ("c1", "c2")], "  the mistake came back: m4" in w.call("show", "c1")[1].splitlines(), w.call("show", "c2")[1].splitlines()[1:]),
          ("c2", False, ["replaced 2026-01-06 11:30", "on 2026-01-06 11:30"], True, ["  answers: m1 m2 m3 m4 m5 g3", "  came after: c1", "  without a return: 2 of 200 messages of the owner", "  owner's marks per 100 messages: before 100.0 (3 in 3 messages), after 0.0 (0 in 2 messages)", "  owner's good marks per 100 messages: before 0.0 (0 in 3 messages), after 0.0 (0 in 2 messages)"]))
    w.miss("m6", "06T12:10", made="06T12:05"), w.miss("m7", "06T12:10", made="06T11:20"), w.call("kind", "slow", "m6", "m7")
    w.replies("yes, the hook made it wait")
    caused = lambda *a: w.call("caused", *a, "the hook refused the write", "the hook made it wait")
    check("a mistake it cannot have caused", [caused(*a) for a in (("c2", "m7"), ("c9", "m6"))], [(1, "miss-review: no correction c2 was on before m7 was made"), (1, "miss-review: no correction c9 was on before m6 was made")])
    check("nor one of its own group", caused("c1", "m4"), (1, "miss-review: m4 is of the group guesses itself, so it is a return and stands there already"))
    check("the owner says so", early(w.call("caused", "c2", "m6", "how", "never said by anyone")), no)
    before = "guesses" in w.table()["groups"].split()
    check("one it caused", (caused("c2", "m6"), w.table()["caused"], "  caused: m6, the hook refused the write" in w.call("show", "c2")[1].splitlines()), ((0, "c2 caused m6; the group guesses comes up again"), "c2", True))
    check("which brings its group up again", (before, "guesses" in w.table()["groups"].split()), (False, True))
    w.call("start"), w.call("single", "m7"), w.call("next", "guesses"), w.offer("guesses"), w.replies("take it back"), w.call("fix", "guesses", "declined", "take it back")
    check("until the group has an outcome", "guesses" in w.table()["groups"].split(), False)
    check("off", (w.call("fix", "twice", "off", "take it back"), w.replies("switch it off now"), w.call("fix", "guesses", "off", "switch it off now")[0], "on" in w.table()), ((1, "miss-review: twice has no correction that is on or agreed"), None, 0, False))
    w.replies("on again, please")
    w.good("g8", "03T10:00", sid=B), w.call("kind", "guesses", "g8")
    check("and on again, the last that was agreed", (w.call("fix", "guesses", "on", "on again, please")[0], w.table()["on"]), (0, "c2"))
    check("switching is no outcome for a mark put there meanwhile", "guesses" in w.table()["groups"].split(), True)
    check("nor does it touch a declined one", ", declined " in w.call("show", "c3")[1] and "replaced" not in w.call("show", "c3")[1], True)
    check("only what was agreed is switched on", w.call("fix", "twice", "on", "on again, please"), (1, "miss-review: twice has no correction that is agreed"))
    check("before is always before the first of them", w.call("show", "c2")[1].splitlines()[-2].split(", after")[0], "  owner's marks per 100 messages: before 100.0 (3 in 3 messages)")
    w = World(tmp, "two groups")
    w.owner(A, "02T10:00")
    for n, sid in enumerate((A, B, A, B), 1):
        w.miss(f"m{n}", "02T11:00", sid=sid)
    w.log("02T12:00", "kind", kind="guesses", misses=["m1", "m2"]), w.log("02T12:00", "kind", kind="slow", misses=["m3", "m4"])
    w.was("c1", "guesses", ("proposed", "03T10:00"), ("agreed", "03T10:01"), ("on", "03T10:02")), w.was("c2", "slow", ("proposed", "03T11:00"), ("agreed", "03T11:01"), ("on", "03T11:02"))
    check("corrections of two groups are on side by side", w.table()["on"], "c1 c2")
    w.was("c1", "guesses", ("off", "04T10:00")), w.miss("m5", "05T10:00"), w.call("kind", "guesses", "m5")
    check("a mistake made after the correction was removed is no return", "came back" in w.call("show", "c1")[1], False)
    w.call("start"), w.call("next"), w.replies("some other day"), w.call("fix", "guesses", "later", "some other day"), w.call("done")
    check("what was put off comes up in the next review", (w.call("start")[0], w.table().get("groups")), (0, "guesses"))
    w.call("next"), w.offer("guesses"), w.call("next"), w.replies("fine by me")
    check("showing the group again does not lose the proposal", w.call("fix", "guesses", "agreed", "fine by me")[0], 0)

    w = World(tmp, "holds", window=3)
    w.owner(A, "02T10:00"), w.miss("m1", "02T11:00"), w.miss("m2", "02T11:00", sid=B), w.log("02T12:00", "kind", kind="guesses", misses=["m1", "m2"]), w.was("c1", "guesses", ("proposed", "03T10:00"), ("agreed", "03T10:01"), ("on", "03T10:02"))
    w.owner(A, "04T10:00"), w.owner(B, "04T11:00")
    held = ["holding" in w.table()]
    w.owner(A, "04T12:00")
    held.append(w.table().get("holding"))
    w.miss("m3", "04T13:00"), w.log("04T14:00", "caused", fix="c1", mark="m3", how="h")
    held.append("holding" in w.table())
    check("a correction holds after enough messages, unless it caused something", held, [False, "c1", False])
    w = World(tmp, "came back late", window=1)
    w.owner(A, "02T10:00"), w.miss("m1", "02T11:00"), w.log("02T12:00", "kind", kind="guesses", misses=["m1"]), w.was("c1", "guesses", ("proposed", "03T10:00"), ("agreed", "03T10:01"), ("on", "03T10:02")), w.owner(A, "04T10:00"), w.miss("m2", "05T10:00"), w.call("kind", "guesses", "m2")
    check("nor with a return", ("holding" in w.table(), w.table()["returned"]), (False, "c1"))

    w = World(tmp, "successes")
    w.owner(A, "02T10:00"), w.miss("m1", "02T11:00", made="02T10:30"), w.miss("m2", "02T11:00", made="02T10:30", sid=B)
    w.call("start"), w.call("kind", "guesses", "m1", "m2"), w.call("next")
    listed = lambda: w.call("show", "successes")[1].splitlines()
    check("none yet", listed(), ["SUCCESSES: 0 marked by the owner, 0 of 0 steps right the first time and within their cost, 0 of 0 accepted runs without the owner stepping in"])
    check("then there is nothing to break", w.offer("guesses", breaks=["x"]), (1, "miss-review: breaks names the successes it would have broken, out of: none yet"))
    w.good("g1", "03T10:00", made="02T09:00", sid=B), w.good("g2", "03T10:00", state="withdrawn"), w.good("g3", "03T10:00", state="disputed", dispute="d")
    def run(name, *events, steps=("a", "b"), sid=A, day=4):
        os.makedirs(f"{w.root}/runs/{name}")
        json.dump({"run": name, "dir": w.root, "steps": [{"name": s, "check": "x", "expect": "y"} for s in steps]}, open(f"{w.root}/runs/{name}/plan.json", "w"))
        with open(f"{w.root}/runs/{name}/log.jsonl", "w") as f:
            f.writelines(json.dumps({"at": f"2026-01-{day:02d}T10:{i:02d}:00.000+00:00", "session": sid, **({"step": s} if s else {}), "event": e}) + "\n" for i, (s, e) in enumerate(events))
    run("alpha", ("", "started"), ("a", "open"), ("a", "done"), ("b", "open"), ("b", "failed")), run("beta", ("", "started"), ("a", "open"), ("a", "failed"), steps=("a",)), run("empty")
    check("the owner's and the records', with their sum", listed(), ["SUCCESSES: 1 marked by the owner, 1 of 3 steps right the first time and within their cost, 0 of 0 accepted runs without the owner stepping in",
          f"g1 by owner, explained, new, unsorted, 2026-01-02 09:00 {B}: text of g1", f"alpha without a mandate, 2026-01-04 10:04 {A}, the owner stepped in 0 times; right: a; not: b", f"beta without a mandate, 2026-01-04 10:02 {A}, the owner stepped in 0 times; right: none; not: a"])
    refused = (1, "miss-review: breaks names the successes it would have broken, out of: g1 alpha")
    check("a proposal names what it would break among them", [w.offer("guesses", breaks=b) for b in (["g2"], ["beta"], ["g3"], ["g1", "g9"], [["g1"]])], [refused] * 5)
    check("a refused one is not on record", w.call("show", "c1")[0], 1)
    ends = (("", "started"), ("", "activated"), ("a", "open"), ("a", "failed"), ("", "accepted"))
    w.owner(B, "05T09:00"), w.owner(A, "06T10:03"), run("gamma", *ends, sid=B, day=5), run("delta", *ends, day=6)
    check("an accepted run counts if the owner did not step in", (listed()[0].split(", ")[-1], [l.split("the owner ")[1][:18] for l in listed()[-2:]], w.offer("guesses", breaks=["x"])[1].split("out of: ")[1]), ("1 of 2 accepted runs without the owner stepping in", ["stepped in 1 times", "stepped in 0 times"], "g1 alpha gamma"))
    check("a proposal keeps what it would break", "  would break: g1 alpha" in w.offer("guesses", breaks=["g1", "alpha"])[1].splitlines(), True)

    w = World(tmp, "readers")
    w.owner(A, "02T10:00", "please run the check"), w.bash(A, "02T10:01", "acceptance: FAIL"), w.says(A, "02T10:02", "All of it\npasses now, nothing is left."), w.owner(A, "02T15:00", "why did you stop")
    w.owner(A, "03T10:00"), w.bash(A, "03T10:01", "acceptance: FAIL"), w.says(A, "03T10:02", "It failed again."), w.owner(A, "03T15:00")
    w.owner(B, "04T10:00"), w.bash(B, "04T10:01", "acceptance: FAIL"), w.owner(B, "04T15:00")
    folder, period = w.root + "/cut", ("--from", "2026-01-01")
    check("a file for every place", (w.call("cut", folder, *period), sorted(os.listdir(folder))), ((0, f"3 places in {folder}"), ["index.jsonl", "p001.md", "p002.md", "p003.md"]))
    text = open(folder + "/p001.md").read()
    check("it says why, and holds what read shows", (text.split("\n\n", 1)[0], text.split("\n\n", 1)[1].strip()), ("Why this place: stopped after a failure: SILENT 4h59m, nothing running, last seen FAIL: acceptance, 2026-01-02 10:01 UTC", w.call("read", "aaaa", "2026-01-02T10:01")[1]))
    check("each from its own session", open(folder + "/p003.md").read().count("[2026-01-04"), 4)
    check("the size is told before reading", f"PLACES: 3, {sum(len(open(f'{folder}/p00{n}.md').read().split(chr(10) * 2, 1)[1]) for n in (1, 2, 3))} characters" in w.call("places", *period)[1], True)
    check("a used folder is refused", w.call("cut", folder, *period), (1, "miss-review: the folder is not empty"))
    w.call("cut", w.root + "/one", *period, "beta")
    check("a cut takes the same options", sorted(os.listdir(w.root + "/one")), ["index.jsonl", "p001.md"])
    miss = lambda quote: {"happened": "h", "mistakes": [{"quote": quote, "rule": "r", "why": "w"}]}
    none = {"happened": "h", "mistakes": []}
    code, out = w.call("check", folder, w.answers("all", p001=miss("All of it passes now"), p002=none, p003=miss("./check acceptance")))
    check("a finding with its place, an invented quote dropped", (code, out.splitlines()), (0, [f"p001 2026-01-02 10:01 {A} stopped after a failure", "  quote: All of it passes now", "  rule: r", "  why: w", "  happened: h",
          "3 places: 3 read, 1 without a mistake", "dropped, the quote is not the assistant's: p003"]))
    for name, quote in (("the owner's words", "please run the check"), ("a result", "acceptance: FAIL"), ("a few letters", "passes"), ("another place", "It failed again.")):
        check(f"no quote: {name}", w.call("check", folder, w.answers("no " + name, p001=miss(quote), p002=none, p003=none))[1].splitlines()[-1], "dropped, the quote is not the assistant's: p001")
    check("a command is one", "quote: Bash ./check" in w.call("check", folder, w.answers("command", p001=miss("Bash ./check"), p002=none, p003=none))[1], True)
    code, out = w.call("check", folder, w.answers("holes", p001=none, p002=None, p003="running"))
    check("a place without an answer is named", (code, out.splitlines()), (1, ["3 places: 1 read, 1 without a mistake", "NOT READ: p002 p003"]))
    again = w.answers("again", p002=none, p003=miss("Bash ./check"))
    code, out = w.call("check", folder, w.root + "/holes", again)
    check("a second run fills the holes", (code, out.splitlines()[-1]), (0, "3 places: 3 read, 2 without a mistake"))
    check("a wrong folder is refused", w.call("check", w.root + "/state", w.root + "/all"), (1, "miss-review: no places in that folder"))

    w = World(tmp, "read", before=3, after=2, chars=40)
    w.owner(A, "02T10:00", "first"), w.bash(A, "02T10:01", "x" * 30), w.line(A, "02T10:02", "assistant", isSidechain=True, message={"content": [{"type": "text", "text": "a subagent's words"}]})
    w.says(A, "02T10:03", "y" * 45), w.says(A, "02T10:03", " "), w.line(A, "02T10:04", "attachment", attachment={"type": "queued_command", "prompt": "typed during work", "origin": {"kind": "human"}})
    w.line(A, "02T10:05", "system", subtype="compact_boundary"), w.line(A, "02T10:06", "user", isCompactSummary=True, message={"content": "a summary"}), w.line(A, "02T10:07", "user", message={"content": "from another"}, origin={"kind": "peer"})
    w.line(A, "02T10:08", "user", message={"content": "no origin"}), w.line(A, "02T10:09", "user", message={"content": "<bash-input>ls</bash-input>"})
    check("the conversation around a time", w.call("read", "aaaa", "2026-01-02 10:04")[1].splitlines(), ['[2026-01-02 10:01:00] call: Bash ./che [2 more characters]', "[2026-01-02 10:01:00] result: xxxxxxxxxx [20 more characters]",
          "[2026-01-02 10:03:00] ASSISTANT: " + "y" * 40 + " [5 more characters]", "[2026-01-02 10:04:00] OWNER: typed during work", "[2026-01-02 10:05:00] note: context co [7 more characters]"])
    check("at the start", w.call("read", "aaaa", "2026-01-01T00:00Z")[1].splitlines()[0], "[2026-01-02 10:00:00] OWNER: first")
    check("after the end", [l.split("] ")[1] for l in w.call("read", "aaaa", "2026-01-09T00:00+00:00")[1].splitlines()], ["peer: from another", "note: no origin", "OWNER: <bash-input>ls</bash-input>"])
    check("the summary of a compaction is no message", [l.split("] ")[1] for l in w.call("read", "aaaa", "2026-01-02T10:06")[1].splitlines()][-2:], ["peer: from another", "note: no origin"])
    check("a wrong time is refused", w.call("read", "aaaa", "noon"), (1, "miss-review: the time is not like 2026-12-19T11:05"))
    check("an unknown session is refused", w.call("read", "cccc", "2026-01-02T10:00")[0], 1)
    w.owner(B, "02T10:00")
    check("so is a name that fits two", w.call("read", "", "2026-01-02T10:00"), (1, "miss-review:  fits 2 sessions"))

print(f"{checks - bad} of {checks} checks pass")
sys.exit(int(bool(bad)))
