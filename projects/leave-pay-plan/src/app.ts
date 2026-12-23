import { parseRequest, planLeave } from './plan'
import { applyChange, compare, currentValues, parseChange } from './release'
import { STARTING_RULES, type Rules } from './rules'

export interface Release { version: number; note: string }
export interface Reply { status: number; body: unknown }

export function createApp() {
  let rules: Rules = STARTING_RULES
  let history: Release[] = [{ version: 1, note: 'Starting rules' }]

  const state = () => ({ version: rules.version, values: currentValues(rules), history })

  return function handle(method: string, path: string, body: unknown): Reply {
    if (method === 'GET' && path === '/health') return { status: 200, body: { ok: true } }
    if (method === 'GET' && path === '/api/rules') return { status: 200, body: state() }
    if (method === 'POST' && path === '/api/reset') {
      rules = STARTING_RULES
      history = [{ version: 1, note: 'Starting rules' }]
      return { status: 200, body: state() }
    }
    if (method === 'POST' && path === '/api/plan') {
      const request = parseRequest(body)
      if (typeof request === 'string') return { status: 400, body: { error: request } }
      return { status: 200, body: { ...planLeave(request, rules), version: rules.version } }
    }
    if (method === 'POST' && (path === '/api/preview' || path === '/api/publish')) {
      const change = parseChange(body)
      if (typeof change === 'string') return { status: 400, body: { error: change } }
      const next = applyChange(rules, change)
      const result = compare(rules, next)
      if (path === '/api/preview') return { status: 200, body: result }
      const note = String((body as { note?: unknown }).note ?? '').trim().slice(0, 200)
      const worse = result.differences.filter((d) => d.worse).length
      if (JSON.stringify(currentValues(rules)) === JSON.stringify(change)) return { status: 409, body: { error: 'Nothing changed, so there is nothing to publish.' } }
      if (worse && note.length < 10) {
        return { status: 409, body: { error: `${worse} sample cases get less protection or pay. Write a sign-off note of at least 10 characters to publish.` } }
      }
      rules = next
      history = [...history, { version: rules.version, note: note || 'No sample case got worse' }].slice(-20)
      return { status: 200, body: state() }
    }
    return { status: 404, body: { error: 'Not found' } }
  }
}
