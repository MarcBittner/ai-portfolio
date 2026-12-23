import { lostAt } from './adoption'
import { STEPS, type Draft } from './quickstart'

export const STAGES = ['New', 'With product', 'Fix shipped', 'Reporters told'] as const
export interface Item { id: string; source: string; platform: string; step: number; title: string; reporters: number; draft: Draft | null; stage: number }

const SEED: Omit<Item, 'stage'>[] = [
  { id: 'FB-1', source: 'Community chat', platform: 'React Native', step: 2, title: 'Pasted the placeholder phrase and got "Invalid seed." with no hint what a valid one looks like', reporters: 14, draft: 'placeholder' },
  { id: 'FB-2', source: 'Issue tracker', platform: 'Node.js', step: 3, title: '"No wallet registered" after copying a short chain name from a blog post', reporters: 9, draft: 'chainname' },
  { id: 'FB-3', source: 'Office hours', platform: 'Node.js', step: 4, title: '"account.getAddress is not a function": the snippet has no await', reporters: 6, draft: 'noawait' },
  { id: 'FB-4', source: 'Hackathon', platform: 'Kotlin', step: 2, title: 'No end-to-end Android sample that shows where the wallet module is registered', reporters: 11, draft: null },
  { id: 'FB-5', source: 'Partner call', platform: 'Swift', step: 2, title: 'Unclear how the iOS app bundles the JavaScript runtime', reporters: 5, draft: null },
  { id: 'FB-6', source: 'Community chat', platform: 'Bare', step: 3, title: 'Hot reload registers the module twice and throws', reporters: 4, draft: 'twice' },
]

let items: Item[] = []
export function reset(): void {
  items = SEED.map((s) => ({ ...s, stage: 0 }))
}
reset()

export const priority = (i: Item) => i.reporters * lostAt(i.platform, i.step)

export function queue() {
  return [...items]
    .sort((a, b) => Number(a.stage === 3) - Number(b.stage === 3) || priority(b) - priority(a))
    .map((i) => ({ ...i, stepName: STEPS[i.step], lost: lostAt(i.platform, i.step), priority: priority(i), stageName: STAGES[i.stage], reply: i.stage >= 2 ? reply(i) : '' }))
}

function reply(i: Item): string {
  return `To the ${i.reporters} developers who reported ${i.id}: the "${STEPS[i.step]}" step on ${i.platform} has been fixed. You wrote: ${i.title}. Please run the quickstart again and tell us if anything still stops you.`
}

export function advance(id: string): boolean {
  const i = items.find((x) => x.id === id)
  if (!i || i.stage >= STAGES.length - 1) return false
  i.stage += 1
  return true
}
