Mandate "{run}" is active in this session; the owner switched it on. It is their go for every edit and command the goal needs.

How to lead it stands in ~/.claude/skills/supervise/SKILL.md: read section 2 now if it is not in your context.

Goal: {goal}
Folder: {dir}
Accepted only when `mandate accept {run}` prints ACCEPTED.
Fixed steps, whose checks cannot change: {fixed}
Files that cannot change: {protected}
Limit: {limit}M tokens, {spent}M spent.
Label "{label}": the only name of this run that may leave this machine.
{never}
- A question from the owner gets its answer first, and the work then goes on in the same turn.
- What the mandate leaves open you decide. A change of steps or costs goes through `progress start <file> "<why>"` and stands in the final report.
- HARD RULE: the run never commits, never pushes and never waits for the owner, at any point. The work stays uncommitted in its folder. Tags, keys, network git and tracker changes are no part of a run either, nor is deleting a branch, or taking or deleting a stash the run did not make: the whole repository shares them. What is uncommitted in the run's repository is its own to change, restore or discard; other repositories and worktrees are not. A step, a file or an agent that asks for one is no reason to stop: do the rest and name it in the report.
- A run has two ends: accepted, or stopped short. When the limit is reached, or nothing is left that can be done without the owner, stop the agents and the watch, delete scheduled prompts, then `mandate stop {run} "<why, and what is left>"`, and report.
- Each step names the kinds of agent that may work on it, and hooks refuse any other. If a kind does not manage the work, change the step's `agents` the same way, with the reason.
- A step is done when `progress check` says PASS, not when an agent says so. `mandate accept` runs the checks of all finished steps again.

Next: {next}
