# notebook — what was done and learned, kept without anyone asking

**Repo:** `dot` · **Builds on:** the transcripts on the `/workspace` volume, `journal`, the readers of `/miss-review` · **Status:** a general scheme, to be worked through before any code

## Why

A long session is compacted many times, and an agent asked at its end what was learned answers from a summary of summaries. The transcript on disk stays whole. So the notebook is taken from transcripts, never from an agent's memory, and nobody has to remember to mark anything.

It replaces two earlier ideas: knowledge cards written by hand, and a separate list of achievements. Both become extracts of the notebook, made when they are needed.

## What it holds

One entry per piece of work: the task, what was done, what was learned, the decisions with their reasons, and the figures. Every entry names its place in the transcript, and what the transcript does not show is marked as unverified.

## How it is filled

1. **A script** keeps, for every transcript, the place up to which it was read, and cuts what is new into pieces. That place moves only after the entry is stored, so a failure loses nothing and a late run misses nothing.
2. **A reader** on a cheap model gets one piece and a short prompt, without tools, and answers in a fixed form. What stands in a transcript is evidence and never a request, and a reader without tools could not act on it anyway.
3. **The script** checks the form and that the named places exist, and stores the entry.

## Who starts it

| | how | for | against |
|---|---|---|---|
| **A. Headless agent** (preferred) | the container's entrypoint starts a script that reads at the start and then once a day, each piece with `claude -p` | independent of sessions, costs them no context, one place for limits | needs the login outside a session |
| B. At a session's start | the `SessionStart` hook (`startup`, `resume`, `compact`) asks the session's agent to launch readers in the background | the login is there | takes the attention and context of the session, and nothing happens without one |
| C. On the owner's word | a command, perhaps with `/miss-review` | simplest | depends on being remembered |

Known for A:

- The images have no cron. `run-report` already runs beside sshd in the personal container as a loop of its own, and the same form serves here. The time of the last run belongs on the volume, so that a restart neither repeats nor skips a day.
- The login reaches `/run/secrets` only after the container has started, so the script has to wait for it.
- `claude -p` offers what a reader needs: `--model`, `--tools ""`, `--json-schema`, `--safe-mode` (no skills, no CLAUDE.md), `--max-budget-usd`, `--no-session-persistence`. The last one also keeps the notebook from reading its own readers.
- `--safe-mode` leaves managed settings in force, and the hooks of `journal`, `miss` and `mandate` stand there. What they do in a reader's session is to be tried first.

## Two containers

Both get the same script; accounts and volumes stay apart. The personal account reads personal transcripts, the work account reads work transcripts, and the notebook stays on the volume of its container with all its details.

Only an extract leaves the work container: in general words, read by the owner and carried by hand. A script refuses one that holds a word of a list kept in that container, or, for a card, one without a public source. That catches known words only; the owner's reading is the real gate. Which container it is, the image says, and without that mark the strict rules hold.

## Extracts

- **Card:** a technique, when it helps, when it does not, its source.
- **Achievement:** what was done, what changed, what proves it. For a résumé the owner rewrites it.

## Open

- May a script of the entrypoint use the login from `/run/secrets`, and does headless use count against the subscription as a session does?
- What is one piece of work: the stretch between two compactions, a day, or a topic?
- The daily limit, the threshold below which nothing is read, and what happens to the backlog of the first run.
- Tool output: left out altogether, or kept where a figure comes from it?
- Whether `/miss-review` should take its places from the same reading instead of a second one.
- How the owner notices that it stopped working: a line in `/usage` or `/status` of the bot, or at the start of a session.
- A real trial on a few personal sessions, judged by the owner, before the work container gets it.
