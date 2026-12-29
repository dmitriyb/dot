The owner marked a mistake as {id}: "{text}"

It may have been made many messages ago. Before you end this turn:
1. Find where it was made. If the place is no longer in your context, search the transcript {transcript}. If several places fit and it matters which, ask with AskUserQuestion.
2. Check what was built on it since.
3. If the work was in fact right, do not agree out of politeness: show the owner the evidence and record a dispute.
4. Record the finding. The quote is your own words or command at that place, copied exactly:
miss explain {id} <<'EOF'
{{"quote": "...", "when": "the situation: what work, at what point", "cause": "why it happened, one sentence", "affected": "what was built on it, or none", "check": "what a script could have seen, or none"}}
EOF
For a dispute, the object is {{"quote": "...", "dispute": "the evidence, one sentence"}}. For a mistake made in another session add "session": "the start of its id".
The situation is no wider than what the transcript shows.
5. Tell the owner in one or two sentences what was wrong, why, and what it affected. Fix only what you are already allowed to change, and propose no general rule: one case is an example, /miss-review joins them. Then do whatever else the message asks.
