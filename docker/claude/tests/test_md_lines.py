#!/usr/bin/env python3
"""Tests of shared/.local/bin/md-lines. Prints each mismatch, exit 1 on any."""
import os, subprocess, sys, tempfile
CMD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "shared", ".local", "bin", "md-lines")
bad = checks = 0


def check(name, got, want):
    global bad, checks
    checks += 1
    if got != want:
        bad += 1
        print(f"FAIL {name}\n  got  {got!r}\n  want {want!r}")


def run(folder, *a):
    r = subprocess.run([sys.executable, CMD, *a], cwd=folder, capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()


CASES = {
    "a paragraph": ("one\ntwo  \n\nthree\nfour\n", "one two\n\nthree four\n"),
    "a list with nested items": ("- one\n  two\n  - three\n    four\n1. five\n   six\n2) seven\n   eight\n* nine\n+ ten\n", "- one two\n  - three four\n1. five six\n2) seven eight\n* nine\n+ ten\n"),
    "a second paragraph of an item": ("- one\n\n    two\n    three\n", "- one\n\n    two three\n"),
    "front matter": ("---\nname: a\ndescription: b\n---\none\ntwo\n", "---\nname: a\ndescription: b\n---\none two\n"),
    "a rule is no front matter": ("one\ntwo\n\n---\nthree\nfour\n", "one two\n\n---\nthree four\n"),
    "fenced code": ("one\n```sh\na\nb\n```\ntwo\nthree\n", "one\n```sh\na\nb\n```\ntwo three\n"),
    "a fence inside a longer or another one": ("````\n```\na\nb\n````\n~~~\n```\nc\nd\n~~~\ne\nf\n", "````\n```\na\nb\n````\n~~~\n```\nc\nd\n~~~\ne f\n"),
    "a fence as an item": ("- ```\n  a\n  b\n  ```\n- c\n  d\n", "- ```\n  a\n  b\n  ```\n- c d\n"),
    "indented code": ("one\n\n    a\n    b\n\n\ta\n\tb\n", None),
    "indented code after a list": ("- one\n  two\n\nthree\n\n    a\n    b\n", "- one two\n\nthree\n\n    a\n    b\n"),
    "a deep indent goes on with a paragraph": ("one\n      two\n", "one two\n"),
    "headings": ("# one\ntwo\nthree\n## four\nfive\n===\nsix\n", "# one\ntwo three\n## four\nfive\n===\nsix\n"),
    "a number sign that is no heading": ("see\n#12 there\n", "see #12 there\n"),
    "a table": ("| a | b |\n|---|---|\n| c | d |\n", None),
    "a quote": ("one\n> two\n> three\n", None),
    "an HTML block": ("<details>\n<summary>a</summary>\n\nb\nc\n</details>\n", "<details>\n<summary>a</summary>\n\nb c\n</details>\n"),
    "a comment": ("one\n<!-- two -->\n", None),
    "a placeholder is text": ("run\n<stage> now\n", "run <stage> now\n"),
    "link definitions": ("[a]: b\n[c]: d\n", None),
    "hard breaks": ("one  \ntwo\nthree\\\nfour\n", "one  \ntwo three\\\nfour\n"),
    "a fence is closed only by a bare one": ("```\na\n``` b\nc\nd\n```\n", None),
    "an indent after a hard break is no code": ("one  \n    two\nthree\n", "one  \n    two three\n"),
    "no line at the end": ("one\ntwo", "one two"),
    "nothing": ("", None),
}

with tempfile.TemporaryDirectory() as tmp:
    for n, (name, (old, new)) in enumerate(CASES.items()):
        path = os.path.join(tmp, f"{n}.md")
        with open(path, "w") as f:
            f.write(old)
        code, out = run(tmp, "--check", path)
        check(f"{name}: --check tells", code, int(new is not None))
        check(f"{name}: and changes nothing", open(path).read(), old)
        check(f"{name}: runs", run(tmp, path)[0], 0)
        check(name, open(path).read(), old if new is None else new)
        check(f"{name}: nothing is left", run(tmp, "--check", path), (0, "1 files, 0 lines wrapped"))

    repo = os.path.join(tmp, "repo")
    os.makedirs(repo + "/sub")
    subprocess.run(["git", "init", "-q", repo], check=True)
    for name in ("a.md", "sub/new.md", "keep.md", "ignored.md", "text.txt"):
        with open(os.path.join(repo, name), "w") as f:
            f.write("one\ntwo\n\nthree\nfour\n")
    os.symlink("a.md", repo + "/link.md")
    with open(repo + "/.gitattributes", "w") as f:
        f.write("keep.md -md-lines\n")
    with open(repo + "/.gitignore", "w") as f:
        f.write("ignored.md\n")
    subprocess.run(["git", "-C", repo, "add", "a.md", "link.md"], check=True)
    check("all files of a repository", run(repo, "--check"), (1, "a.md: 2 wrapped lines, the first at 2\nsub/new.md: 2 wrapped lines, the first at 2\n2 files, 4 lines wrapped"))
    check("are joined", run(repo), (0, "2 files, 4 lines joined"))
    check("the exempt one is not", open(repo + "/keep.md").read(), "one\ntwo\n\nthree\nfour\n")
    os.remove(repo + "/a.md")
    check("a deleted file is no error", run(repo, "--check"), (0, "1 files, 0 lines wrapped"))
    code, out = run(repo, "--fix")
    check("an unknown option is refused", (code, out.startswith("One line per paragraph")), (1, True))

print(f"{checks - bad} of {checks} checks pass")
sys.exit(int(bool(bad)))
