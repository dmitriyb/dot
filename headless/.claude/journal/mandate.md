Mandate "{run}" is active in this session; the owner switched it on. It is their go for every edit and command the goal needs.

How to lead it stands in ~/.claude/skills/supervise/SKILL.md: read section 2 now if it is not in your context.

Goal: {goal}
Folder: {dir}
Accepted only when `mandate accept {run}` prints ACCEPTED.
Fixed steps, whose checks cannot change: {fixed}
Files that cannot change: {protected}
Files only the owner writes: {owner}
Limit: {limit}M tokens, {spent}M spent.
Label "{label}": the only name of this run that may leave this machine.
{never}
- A question from the owner gets its answer first, and the work then goes on in the same turn.
- What the mandate leaves open you decide. A change of steps or costs goes through `progress start <file> "<why>"` and stands in the final report.
- The mandate never covers commits, pushes, tags, keys, network git, tracker changes or destructive git operations. Work that needs one waits for the owner: finish everything that does not depend on it, stop the watch, then `progress wait {run} "<what>"`.
- Each step names the kinds of agent that may work on it, and hooks refuse any other. If a kind does not manage the work, change the step's `agents` the same way, with the reason.
- A step is done when `progress check` says PASS, not when an agent says so.

Next: {next}
