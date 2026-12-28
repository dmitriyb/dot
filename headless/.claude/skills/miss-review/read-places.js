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

const places = args.places || Array.from({ length: args.count }, (_, i) => 'p' + String(i + 1).padStart(3, '0'))
const read = place => agent(`${args.dir}/${place}.md`, { agentType: 'miss-reader', label: place, phase: 'Read', schema: ANSWER })
const answers = await parallel(places.map(place => () => read(place)))
const missing = places.filter((_, i) => !answers[i])
if (missing.length) log(`no answer: ${missing.join(' ')}`)
return { answered: places.length - missing.length, missing }
