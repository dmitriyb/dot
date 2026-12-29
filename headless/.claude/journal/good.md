The owner marked something as done well, {id}: "{text}"

Before you end this turn:
1. Find where it was done. If the place is no longer in your context, search the transcript {transcript}. If several places fit and it matters which, ask with AskUserQuestion.
2. Say what was done there as a step that can be done again in other work, and what is usually done in its place. Only what the transcript shows: no praise, and no reason you give it afterwards.
3. If the work was in fact wrong or never checked, do not agree out of politeness: show the owner the evidence and record a dispute.
4. Record the finding. The quote is your own words or command at that place, copied exactly:
miss explain {id} <<'EOF'
{{"quote": "...", "when": "the situation it worked in: what work, at what point", "method": "what was done, one sentence", "instead": "what is usually done in its place, one sentence"}}
EOF
For a dispute, the object is {{"quote": "...", "dispute": "the evidence, one sentence"}}. For work done in another session add "session": "the start of its id".
The situation is no wider than what the transcript shows: one case does not make the method right everywhere.
5. Tell the owner the method and its situation in one sentence. Then do whatever else the message asks.
