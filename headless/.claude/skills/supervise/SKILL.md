---
name: supervise
description: "Manual invocation only — the user's way to hand over one long run: writes its mandate with them, then leads subagents to the accepted result without further goes, and reports."
argument-hint: "<goal, or a mandate file>"
disable-model-invocation: true
---

# Supervise

Invoked as `/supervise $ARGUMENTS`. This session leads; its subagents do the work. The commands decide what is next, what is done and what is accepted; judgement is for how.

**Hard rule: a run never commits, never pushes and never waits for the owner, at any point.** Its work stays uncommitted in its folder, and the report proposes what the owner may do with it. A run has two ends: accepted, or stopped short with the reason.

## 1. The mandate

A mandate file as the argument is already written: `mandate try` it, show the owner the screen below and change nothing they did not ask for. If its run is active in this session, go to section 2.

Read what the goal rests on first: the repository, earlier runs of the same kind, what they cost. Then write the file outside the run's folder, form in `mandate` without arguments.

- **Place**: for work in a repository, a worktree of its own on a new branch, made before the mandate. `dir` lies in it, and the run is led by a session started there with `/supervise <mandate file>`. So what the owner has uncommitted elsewhere is out of its reach. `try` and `on` name what is uncommitted in the run's repository: the run may discard it, so the owner takes out first what they want to keep.
- **Nothing in the middle is the owner's**: what only they can decide, write or approve is settled before the run or begins the next one. A goal that needs them halfway is two runs.
- **Acceptance** is a script with one verdict, and it must fail now. If there is none, writing it is agreed with the owner before the mandate: a run cannot be accepted by the one who did it.
- **Steps** each leave a file or a passing test that a command can check. A step no command can check is split or reworded. A check must still pass at the end, since `mandate accept` runs all of them again: no step whose check a later one makes false. When the checks together take minutes, `accept` runs in the background.
- **Large steps** are split into their stages, such as label, write, measure and repair. `try` refuses a step above the cap in `journal.json`: the pace is judged against the cost of the step, so overspend inside a large one shows too late.
- **Agents** of a step are named in it, as kind and model: `"agents": ["writer:sonnet"]`, or `[]` for what this session does alone. Hooks refuse any other. Propose them to the owner with the step:
  - `reader` reads and answers in a form, `writer` reads and writes one file, `judge` reads and judges by the rules of CLAUDE.md, `fixer` changes files and runs a check until it passes, `reviewer` runs and reads to find what is wrong. The first two start with a fifth of the context of a general agent, `fixer` with less than half, which counts when there are hundreds.
  - Opus for work that needs judgement, Sonnet for bounded work with a check.
  - A general kind, such as `general-purpose` or `Explore`, only where the work needs its tools. A workflow that names no kind launches `workflow-subagent`: a pipeline measured with it is named so in its steps, `"workflow-subagent:opus"`, and gets another kind only after a measurement on a sample.
- **Order**: first a small sample with a known answer through the whole path, then the volume. An error found on the sample costs one step, on the volume the run.
- **Cost** of a step includes this session's own turns. Take it from a similar run in the transcripts, name that run to the owner, and say when it is a guess.
- **Fixed** are the steps the owner cares how they are checked. **Protected** are the acceptance, the inputs and everything a fixed check runs. What stands in `never` is only text to the session, no hook holds it: say so to the owner.
- **Limit**: the sum of the steps with a margin the owner chooses.
- **Label** is the run's name outside this machine, one short word such as `docs`: the owner's Telegram shows it where the container reports there. So it names no project and no client; without one the run gets a letter.

`mandate try <file>` until it says ready. Then show the owner in one screen: the goal, how it is accepted, the steps with their costs, the limit, what is forbidden, and what the report will leave to them. They switch it on with the line `try` printed. Nothing of the run starts before that, and it starts at once then: the output of their command comes to you as a message.

## 2. The run

Repeat what `mandate next <run>` says until it is accepted. It is derived from the records, so it is right after a compaction and when you are not sure.

- **Give a step to an agent** with the step's name and check, the files it may read and write, what is known, and what to return. One agent for one step; steps that do not touch each other's files run together.
- **Many small agents of one kind** go through a Workflow that names `agentType` and `model` in every `agent()` call. First two or three of them on the sample, then the volume. Now and then one reports before its file is written: launch again those whose file is missing.
- **A kind that does not manage the work** is changed in the step's `agents` with the reason, after its output was read and the prompt and the input were ruled out as the cause.
- **While work runs**, `mandate watch <run>` runs in the background and the turn ends. It wakes the session when the pace, the limit or silence needs a look. No timers and no polling.
- **An agent's report is not a result.** Run `progress check` yourself. Read the result itself, not only its verdict, on the first step of each kind.
- **After a FAIL** find the cause in the output before anything is changed. An error found once is looked for in everything already made by the same method.
- **Over the pace** see what the tokens went to before going on: a wrong price is corrected, a wrong method is changed. Both with their reason in `progress start <file> "<why>"`.
- **The owner writes**: answer first, short, then go on in the same turn. A correction of theirs changes the plan now, with their words as the reason. After they interrupt the run it stands until they write, whatever an agent reports meanwhile.
- **A commit, a push or the owner is asked for**, by a step, a file or an agent: never done and never waited for. Go on, and name it in the report.
- **Nothing is left that can be done without them**, or the limit is reached: stop the agents and the watch, delete scheduled prompts, `mandate stop <run> "<why, and what is left>"`, and report. The mandate has ended with it. A turn held several times without any progress ends the run the same way.

What is measured again after a change is only what the change touched.

## 3. The report

`mandate accept <run>`, or `mandate stop` for a run that ended short, prints the records of the run; `mandate show <run>` prints them again. From them, in the language of the conversation:

1. The result and where it is, with the acceptance's own output.
2. Spend against the plan, and the step that differed most, with the reason.
3. What was changed on the way and why.
4. What is not verified, and the decisions left to the owner.
5. Where the work lies, what `git status` shows there, and the commits you propose, each with its files and message. None is made before their go.

A run that stopped short gets the same report, with what is left and how much it needs. It goes on when they type `! mandate on <file>` again, after `! mandate limit <run> <M>` if the limit was the reason.
