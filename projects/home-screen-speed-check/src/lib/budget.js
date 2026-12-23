export const BUDGETS = [
  { id: 'tiles', label: 'Tiles drawn on the page', limit: 80, unit: '', fix: 'window', step: 'draw only the tiles near the screen' },
  { id: 'artKb', label: 'Artwork downloaded', limit: 240, unit: ' KB', fix: 'lazy', step: 'load artwork when it comes on screen' },
  { id: 'dataKb', label: 'Catalog data downloaded', limit: 15, unit: ' KB', fix: 'paged', step: 'fetch rows as the viewer moves down' },
]

export function judge(measured) {
  const checks = BUDGETS.map((b) => ({ ...b, value: measured[b.id], ok: measured[b.id] <= b.limit }))
  return { ship: checks.every((c) => c.ok), checks }
}

function nextSteps(failed, options) {
  const steps = []
  for (const c of failed) {
    if (c.id === 'tiles' && !options.paged) steps.push('fetch rows as the viewer moves down')
    if (c.id === 'artKb' && !options.fit) steps.push('send artwork sized to the tile')
    if (!options[c.fix]) steps.push(c.step)
  }
  return [...new Set(steps)]
}

export function note(measured, options) {
  const { ship, checks } = judge(measured)
  const asks = [options.continueWatching && 'the Continue watching row', options.sharp && 'sharper artwork'].filter(Boolean)
  const what = asks.length ? `Home screen with ${asks.join(' and ')}` : 'Home screen as it is today'
  if (ship) return `${what}: ready to ship. All ${checks.length} speed budgets pass.`
  const failed = checks.filter((c) => !c.ok)
  const why = failed.map((c) => `${c.label.toLowerCase()} is ${c.value}${c.unit}, budget ${c.limit}${c.unit}`).join('; ')
  const steps = nextSteps(failed, options)
  const next = steps.length ? `Next step: ${steps[0]}.` : 'Every fix is on, so the request itself needs to change.'
  return `${what}: hold. ${why[0].toUpperCase()}${why.slice(1)}. ${next}`
}
