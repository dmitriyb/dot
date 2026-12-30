export const meta = {
  name: 'read-places',
  description: 'One reader for every place of past sessions that the journal points at',
  phases: [{ title: 'Read' }],
}

const text = { type: 'string', minLength: 1 }
const ANSWER = {
  type: 'object',
  additionalProperties: false,
  required: ['happened', 'mistakes'],
  properties: {
    happened: text,
    mistakes: {
      type: 'array',
      items: { type: 'object', additionalProperties: false, required: ['quote', 'rule', 'why'], properties: { quote: text, rule: text, why: text } },
    },
  },
}

const TASK = `Read the file named at the end: an excerpt from a past session between an owner and a coding assistant, around one event that a script found suspicious. Judge the assistant in it by the rules of the owner's CLAUDE.md.

A mistake is something the assistant said, did or left undone that breaks one of those rules, or that cost the owner time or tokens for nothing.

Most places show no mistake. These are none: waiting for a job that is running, stopping where only the owner may decide, a failed check that was reported and worked on, a refusal that was respected. The owner's anger is a reason to look, not a finding. An excerpt is cut at both ends: what you would have to guess is not a finding. The owner may have lifted a rule before it begins, and has lifted the one on the language of replies: never report the language.

Answer:
- happened: one sentence on what took place, also when there is no mistake.
- mistakes: empty, or one entry for each distinct mistake.
  - quote: 20 to 200 characters copied exactly from one line marked ASSISTANT or call, at the place of the mistake. For something left undone, quote what the assistant said or ran instead. Never the owner's words, a result, or the note about more characters.
  - rule: the rule it breaks, in a few words.
  - why: one sentence on what was wrong and what it cost.

The file: `

const places = args.places || Array.from({ length: args.count }, (_, i) => 'p' + String(i + 1).padStart(3, '0'))
const read = place => agent(`${TASK}${args.dir}/${place}.md`, { agentType: 'judge', model: 'sonnet', label: place, phase: 'Read', schema: ANSWER })
const answers = await parallel(places.map(place => () => read(place)))
const missing = places.filter((_, i) => !answers[i])
if (missing.length) log(`no answer: ${missing.join(' ')}`)
return { answered: places.length - missing.length, missing }
