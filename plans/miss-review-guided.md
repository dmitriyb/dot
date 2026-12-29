# miss-review — a guided review with a full history of corrections

**Repo:** `dot` · **Builds on:** `miss`, `miss-review`, `journal`, the `/miss-review` skill · **Status:** stage 1 built and tested on generated records, not yet used in a real review; stage 2 after real use

## Why

Today the skill asks the agent to read a list, join marks, and offer up to three corrections in one report. The order of that work is held by prose. Three things follow:

- Groups beyond the limit are left out of the report without a word.
- The history keeps what was proposed last. An earlier correction that did not help is stored but not shown, so it can be offered again.
- Nothing says that a mistake came back after its correction, or that a correction caused a mistake of another kind.

The review becomes a path that a script leads: the script knows what is next and what became of everything before; the agent judges and talks; the owner decides.

## The review

1. **Preliminary groups.** The script hands over every mark not yet reviewed, `miss:` and `good:` alike. The agent puts each into a known group, a new group, or leaves it single.
2. **The table.** Printed by the script before any proposal: new marks, marks left from before, singles, groups to go through, corrections that are on, and of those how many saw their mistake again.
3. **One group at a time**, the most frequent first, with no limit on their number. The script prints the group: what it is, its marks, which are new and which were there before, every earlier correction with its outcome, the marks that came after it was switched on, and the successes to hold a proposal against. The agent offers one correction in the form "when, do, instead of, not tried in".
4. **Discussion**, as long as it takes. What it ends in is recorded with the owner's words: agreed, declined, or put off. An agreed correction is linked to the group and to the marks it answers, and to the correction it replaces.
5. **Next group.** The script refuses to move on while the current one has no outcome.
6. **Singles**, as a list at the end. The owner may say that some of them resemble each other or a known group; they are joined, and a group that this makes ready goes through steps 3 to 5. A mistake that was corrected in place, with no rule to draw from it, is closed as such and does not come up again.

## The history

An append-only log, from which the state is always derived. It is a graph:

- **Nodes:** mark, group, correction. A reworked correction is a new node, never an edit of the old one.
- **Edges:** a mark belongs to a group; a correction answers a group and the marks known then; a correction replaces an earlier one; a mark **came back** after a correction; a mark was **caused by** a correction, whether that grew from a `miss:` or from a `good:`.
- **A mark:** new, then in a group, single, or corrected in place; then reviewed.
- **A correction:** proposed, then agreed, declined or put off; then on; then holds, came back, caused another, or removed.

Reviewed is not solved. A mark is reviewed once its group has an outcome. A correction holds only after it has been on over enough of the owner's messages with no return of its mistake, and the table keeps the two numbers apart.

`came back` is derived by the script: a mark of the same group, made after the correction was switched on. `caused by` is a judgement: the script lists the marks made since, the agent names the place where the correction changed the work, and the owner confirms. Coming later is not enough.

## Who holds what

- **Script:** statuses, order, table, history, links that follow from times, the conditions of a proposal (its situation, several sessions or the owner's words, the successes it would break), refusal to skip a group.
- **Hook:** after a compaction returns the open review and its current group to the session that leads it, so that nothing depends on the agent's memory. Other sessions are not told of it; a new one goes on from the same group when the skill is invoked. When the owner marks a new mistake, names the groups whose correction is on, so that a return is linked at once and not at the next review.
- **Skill:** only the judgement: what belongs together, what to offer, how to test it on past sessions, how to talk about it.

## Stage 1 — in the present commands

### Acceptance criteria

- [x] The table is printed by one command, and each of its numbers can be opened as a list of marks or groups.
- [x] Every group that meets the conditions is gone through in one review; what does not meet them is listed with the reason.
- [x] The next group is refused while the current one has no outcome; an outcome needs the owner's words from the session.
- [x] A review interrupted by a compaction or a new session goes on from the same group.
- [x] A group shows all its earlier corrections with their outcomes.
- [x] A mark made after its correction was switched on is shown as a return without anyone linking it by hand.
- [x] A mark can be linked to the correction that caused it, and that correction then asks to be reworked or removed.
- [x] Reviewed marks and those corrected in place do not come up again.
- [x] The present records are read as they are, with nothing lost.

## Stage 2 — a command-line tool of its own

After several real reviews, not before: use will show which commands are needed. It starts with a new repository and a specification in the spex format, written and reviewed before any code; what stage 1 taught goes into that specification.

One tool takes over what is spread over `miss`, `miss-review` and the parts of `journal` they use, the skill works only through its commands, and the hooks call it too.

To decide in the specification: the language, the store (the log as now, or a database if the graph outgrows it), how the records of stage 1 are carried over, and what of it the work container may use.
