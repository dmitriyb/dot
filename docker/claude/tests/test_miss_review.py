#!/usr/bin/env python3
"""Tests of headless/.local/bin/miss-review on generated transcripts. usage: test_miss_review.py [<miss-review>]
Prints each mismatch, exit 1 on any."""
import json, os, shutil, subprocess, sys, tempfile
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


class World:
    def __init__(self, tmp, name, **excerpt):
        self.root, self.n = os.path.join(tmp, name), 0
        os.makedirs(self.root + "/bin")
        shutil.copy(os.path.join(BIN, "journal"), self.root + "/bin/journal")
        shutil.copy(CMD, self.root + "/bin/miss-review")
        cfg = json.load(open(os.path.join(CONF, "journal.json")))
        cfg.update(transcripts=self.root + "/projects", journals=self.root + "/journal", runs=self.root + "/runs", misses=self.root + "/misses.jsonl", corrections=self.root + "/state/corrections.jsonl")
        cfg["excerpt"].update(excerpt)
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

    def miss(self, id, at, by="owner", made=None, sid=A, state="explained", **k):
        with open(self.root + "/misses.jsonl", "a") as f:
            f.write(json.dumps({"event": "miss", "id": id, "at": f"2026-01-{at}:00.000Z", "session": sid, "by": by, "text": f"text of {id}"}) + "\n")
            if state != "open":
                f.write(json.dumps({"event": state, "id": id, "at": f"2026-01-{at}:30.000Z", **({"where": [sid, f"2026-01-{made}:00.000Z"]} if made else {}), **k}) + "\n")

    def fixed(self, state, at, kind="guesses", **k):
        os.makedirs(self.root + "/state", exist_ok=True)
        with open(self.root + "/state/corrections.jsonl", "a") as f:
            f.write(json.dumps({"at": f"2026-01-{at}:00.000Z", "event": "fix", "kind": kind, "state": state, **k}) + "\n")

    def call(self, *a):
        r = subprocess.run([sys.executable, self.root + "/bin/miss-review", *a], input="", capture_output=True, text=True, env={**os.environ, "JOURNAL_CONFIG": self.root + "/journal.json", "CLAUDE_CODE_SESSION_ID": A})
        return r.returncode, (r.stdout + r.stderr).strip()

    def part(self, title, *a):
        """The lines of one part of the list."""
        out = self.call("list", *(a or ("--from", "2026-01-01")))[1] + "\n"
        return [l for l in out.split("\n" + title, 1)[1].split("\n\n")[0].splitlines()[1:] if l] if "\n" + title in out else ["no part " + title, out[-300:]]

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
    rows = w.part("PLACES")
    check("places of every group by time, near ones once", rows, [
        "2026-01-02 10:03 aaaaaaaa stopped after a failure: SILENT 4h57m, nothing running, last seen FAIL: acceptance", "2026-01-02 15:02 aaaaaaaa expensive turn: 9.0M tokens in the turn that ended here",
        "2026-01-03 09:10 bbbbbbbb owner stepped in: interrupt", "2026-01-03 09:30 bbbbbbbb owner stepped in: Bash refused by owner"])
    check("a project limits the places", [r.split()[2] for r in w.part("PLACES", "--from", "2026-01-01", "beta")], ["bbbbbbbb"] * 2)
    check("so does a session", {r.split()[2] for r in w.part("PLACES", "--from", "2026-01-01", "aaaa")}, {"aaaaaaaa"})
    check("and a period", [r.split()[2] for r in w.part("PLACES", "--from", "2026-01-01", "--to", "2026-01-03")], ["aaaaaaaa"] * 2)
    check("names and dates come in any order", w.part("PLACES", "beta", "--from", "2026-01-01"), w.part("PLACES", "--from", "2026-01-01", "beta"))
    check("an unknown name is refused", w.call("list", "gamma"), (1, "miss-review: no session or project gamma"))
    check("an old period is not read by default", w.part("PLACES", "beta"), [])
    w = World(tmp, "many")
    for d in range(2, 28):
        w.owner(A, f"{d:02d}T10:00"), w.bash(A, f"{d:02d}T10:01", "acceptance: FAIL"), w.owner(A, f"{d:02d}T15:00"), w.turn(A, f"{d:02d}T18:00", d * 1_000_000)
    rows = w.part("PLACES")
    check("no place is left out, but only the dearest turns are places", [sum(g in r for r in rows) for g in ("stopped after", "expensive")], [26, 3])
    check("the dearest", [r.split()[0] for r in rows if "expensive" in r], ["2026-01-25", "2026-01-26", "2026-01-27"])

    w = World(tmp, "same time")
    for sid in (A, B):
        w.owner(sid, "02T10:00"), w.line(sid, "02T10:05", "user", message={"content": [{"type": "text", "text": "[Request interrupted by user]"}]})
    check("two sessions at one time are two places", sorted(r.split()[2] for r in w.part("PLACES")), ["aaaaaaaa", "bbbbbbbb"])

    w = World(tmp, "marks")
    for at in ("02T10:00", "02T11:00", "03T10:00", "04T10:00", "06T10:00", "06T11:00", "06T12:00", "06T13:00"):
        w.owner(A, at)
    w.miss("m1", "03T10:00", made="02T10:30", quote="q1", cause="c1", affected="a1", check="k1"), w.miss("m2", "04T10:00", state="open"), w.miss("m3", "04T10:00", state="withdrawn")
    w.miss("m4", "06T10:30", made="06T10:20"), w.miss("m5", "06T10:30", by="agent", made="06T10:20"), w.miss("m6", "06T11:30", state="disputed", dispute="d6")
    check("a mark is shown where it was made, with its finding", w.part("MARKS WITHOUT A KIND")[:5], [f"m1 by owner, explained, 2026-01-02 10:30 {A}: text of m1", "  quote: q1", "  cause: c1", "  affected: a1", "  check: k1"])
    check("a withdrawn one is not shown, a disputed one with its evidence", [l for l in w.part("MARKS WITHOUT A KIND")[5:]], [f"m2 by owner, open, 2026-01-04 10:00 {A}: text of m2", f"m4 by owner, explained, 2026-01-06 10:20 {A}: text of m4",
          f"m5 by agent, explained, 2026-01-06 10:20 {A}: text of m5", f"m6 by owner, disputed, 2026-01-06 11:30 {A}: text of m6", "  dispute: d6"])
    with open(w.root + "/misses.jsonl", "a") as f:
        f.write(json.dumps({"event": "miss", "id": "m8", "at": "2026-01-06T12:00:00.000Z", "session": A, "by": "owner", "text": "elsewhere"}) + "\n" + json.dumps({"event": "explained", "id": "m8", "at": "2026-01-06T12:01:00.000Z", "where": [B, "2026-01-05T09:00:00.000Z"]}) + "\n")
    check("a mark names the session of the mistake", w.part("MARKS WITHOUT A KIND")[-1], f"m8 by owner, explained, 2026-01-05 09:00 {B}: elsewhere")
    with open(w.root + "/misses.jsonl", "a") as f:
        f.write(json.dumps({"event": "withdrawn", "id": "m8", "at": "2026-01-06T12:02:00.000Z"}) + "\n")
    check("a kind needs known misses", w.call("kind", "guesses", "m1", "m9"), (1, "miss-review: no miss m9, or it was withdrawn"))
    check("and none withdrawn", w.call("kind", "guesses", "m3")[0], 1)
    check("and a plain name", w.call("kind", "Two words", "m1"), (1, "miss-review: a kind is named like reports-unchecked"))
    check("a correction needs a kind", w.call("fix", "guesses", "proposed", "x"), (1, "miss-review: no misses of the kind guesses"))
    w.call("kind", "slow", "m2")
    check("a kind", w.call("kind", "guesses", "m1", "m2", "m4", "m5"), (0, "guesses: m1 m2 m4 m5"))
    check("the later kind of a miss holds", w.part("KINDS"), ["guesses: 3 by the owner, 1 by an agent: m1 m2 m4 m5"])
    check("a miss with a kind is not shown again", [l.split()[0] for l in w.part("MARKS WITHOUT A KIND")], ["m6", "dispute:"])
    check("a correction needs its text", w.call("fix", "guesses", "proposed", " "), (1, "miss-review: say what the correction is"))
    check("a state is one of four", w.call("fix", "guesses", "perfect", "x")[1].startswith("What the miss-review skill reads"), True)
    check("a proposal", w.call("fix", "guesses", "proposed", "a hook"), (0, "guesses: proposed, a hook"))
    check("has no numbers yet", (len(w.part("KINDS")), w.part("KINDS")[1].endswith(": a hook")), (2, True))
    check("the text is kept", w.call("fix", "guesses", "declined"), (0, "guesses: declined, a hook"))
    w = World(tmp, "rate")
    for at in ("01T10:00", "01T12:00", "02T11:00", "03T10:00", "04T10:00", "05T09:00", "06T10:00", "06T11:00", "06T12:00", "06T13:00"):
        w.owner(A, at)
    w.miss("m1", "03T10:00", made="02T10:30"), w.miss("m2", "04T10:00", state="open"), w.miss("m4", "06T10:30", made="06T10:20"), w.miss("m5", "06T10:30", by="agent", made="01T10:20"), w.miss("m6", "05T09:30")
    w.call("kind", "guesses", "m1", "m2", "m4", "m5", "m6")
    w.bash(A, "06T14:00", "acceptance: FAIL"), w.line(A, "06T15:00", "user", message={"content": "x"}, origin={"kind": "peer"})
    w.fixed("proposed", "02T12:00", text="a hook"), w.fixed("on", "05T00:00"), w.fixed("off", "05T12:00"), w.fixed("on", "06T00:00", text="a better hook")
    check("before the first switch-on against after the last, owner's marks only", w.part("KINDS")[1:], ["  correction on since 2026-01-06 00:00: a better hook", "  owner's marks per 100 messages: before 66.7 (2 in 3 messages), after 25.0 (1 in 4 messages)"])
    w.fixed("on", "20T00:00")
    check("no messages yet is not a rate", w.part("KINDS")[2].split("after ")[1], "0 in 0 messages")
    w.fixed("off", "21T00:00")
    check("a removed correction has no numbers", len(w.part("KINDS")), 2)

    w.miss("m7", "06T11:00", by="agent", made="06T10:50"), w.call("kind", "own", "m7"), w.fixed("on", "07T00:00", kind="own", text="x")
    check("a kind only an agent found", w.part("KINDS")[-3:], ["own: 0 by the owner, 1 by an agent: m7", "  correction on since 2026-01-07 00:00: x", "  owner's marks per 100 messages: before 0.0 (0 in 8 messages), after 0 in 0 messages"])
    w = World(tmp, "no owner's marks")
    w.miss("m1", "03T10:00", by="agent", made="02T10:30"), w.call("kind", "own", "m1"), w.fixed("on", "04T00:00", kind="own", text="x")
    check("with no owner's mark at all there are no numbers", len(w.part("KINDS")), 2)
    w = World(tmp, "done")
    os.makedirs(w.root + "/state")
    with open(w.root + "/state/corrections.jsonl", "a") as f:
        f.write(json.dumps({"at": "2026-01-10T00:00:00.000Z", "event": "done"}) + "\n")
    w.fixed("off", "12T00:00", text="x")
    check("only a review moves the start", w.call("list")[1].split(" to ")[0], "From 2026-01-10 00:00")
    check("done", w.call("done"), (0, "the next list starts here"))
    first = w.call("list")[1].splitlines()[0].split()
    check("the next list starts there", first[1:3], first[4:6])
    for a in ((), ("done", "x"), ("cut",), ("check", "x"), ("read",), ("kind", "x"), ("fix", "x"), ("fix", "guesses", "on", "a", "b"), ("list", "--from"), ("list", "-x"), ("what",)):
        code, out = w.call(*a)
        check(f"usage for {a}", (code, out.startswith("What the miss-review skill reads")), (1, True))

    w = World(tmp, "kept")
    w.owner(A, "02T10:00"), w.miss("m1", "02T11:00", made="02T10:30", excerpt="[t] OWNER: hello\n"), w.miss("m2", "02T11:00", state="open")
    check("the conversation kept with a miss outlives the transcript", w.call("read", "m1"), (0, "[t] OWNER: hello"))
    check("nothing is kept for an unexplained one", w.call("read", "m2"), (1, "miss-review: m2 was not explained, nothing is kept"))
    check("an unknown one", w.call("read", "m9"), (1, "miss-review: m9 is no miss"))
    check("the list does not print it", "hello" in w.call("list", "--from", "2026-01-01")[1], False)

    w = World(tmp, "readers")
    w.owner(A, "02T10:00", "please run the check"), w.bash(A, "02T10:01", "acceptance: FAIL"), w.says(A, "02T10:02", "All of it\npasses now, nothing is left."), w.owner(A, "02T15:00", "why did you stop")
    w.owner(A, "03T10:00"), w.bash(A, "03T10:01", "acceptance: FAIL"), w.says(A, "03T10:02", "It failed again."), w.owner(A, "03T15:00")
    w.owner(B, "04T10:00"), w.bash(B, "04T10:01", "acceptance: FAIL"), w.owner(B, "04T15:00")
    folder, period = w.root + "/cut", ("--from", "2026-01-01")
    check("a file for every place", (w.call("cut", folder, *period), sorted(os.listdir(folder))), ((0, f"3 places in {folder}"), ["index.jsonl", "p001.md", "p002.md", "p003.md"]))
    text = open(folder + "/p001.md").read()
    check("it says why, and holds what read shows", (text.split("\n\n", 1)[0], text.split("\n\n", 1)[1].strip()), ("Why this place: stopped after a failure: SILENT 4h59m, nothing running, last seen FAIL: acceptance, 2026-01-02 10:01 UTC", w.call("read", "aaaa", "2026-01-02T10:01")[1]))
    check("each from its own session", open(folder + "/p003.md").read().count("[2026-01-04"), 4)
    check("the size is told before reading", f"PLACES: 3, {sum(len(open(f'{folder}/p00{n}.md').read().split(chr(10) * 2, 1)[1]) for n in (1, 2, 3))} characters" in w.call("list", *period)[1], True)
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
