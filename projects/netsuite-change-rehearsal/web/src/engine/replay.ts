import type { Row } from './csv'
import { evaluate, unmet } from './formula'
import { message, runScript, watch } from './script'
import type { Setup } from './setup'
import type { Stage } from './types'

export const TYPED = 'TYPED'

export interface Outcome {
  rec: Row
  entered: boolean
  approved: boolean
  sent: boolean
  stage: Stage | null
  why: string
  file: string
  loud: boolean
}

function arrive(order: Row, columns: string[], setup: Setup): { rec: Row; context: string; channel: string } {
  const rec: Row = {}
  for (const f of setup.fields) rec[f] = ''
  for (const c of setup.connectors) for (const m of c.mappings) rec[m.generate.toLowerCase()] = ''
  for (const c of columns) rec[c] = c.startsWith('customer.') || c === 'tranid' ? order[c] : ''
  const connector = setup.connectors.find((c) => c.source === order.source)
  if (connector)
    for (const m of connector.mappings) {
      const value = m.hardCodedValue ?? order[m.extract!.toLowerCase()]
      // A column the orders do not have is unknown, not blank, so a rule that reads it cannot be judged.
      if (value === undefined) delete rec[m.generate.toLowerCase()]
      else rec[m.generate.toLowerCase()] = value
    }
  else for (const c of columns) rec[c] = order[c]
  Object.assign(rec, { type: 'SalesOrd', id: order.tranid, transaction: order.tranid, mainline: 'T', voided: 'F', orderstatus: 'A' })
  return { rec, context: connector?.context ?? 'USERINTERFACE', channel: connector?.name ?? 'A person' }
}

/** Sends one order through the setup in NetSuite's order: arrive, check fields, scripts, approval, feed. */
export function replay(order: Row, columns: string[], setup: Setup): Outcome {
  const { rec, context, channel } = arrive(order, columns, setup)
  const out: Outcome = { rec, entered: false, approved: false, sent: false, stage: null, why: '', file: '', loud: false }
  const stop = (stage: Stage, why: string, file: string, loud: boolean): Outcome => ({ ...out, stage, why, file, loud })
  const attempt = <T>(file: string, run: () => T, otherwise: T): T => {
    try {
      return run()
    } catch (e) {
      if (!setup.unreadable.has(file)) setup.unreadable.set(file, message(e))
      return otherwise
    }
  }

  for (const f of setup.required) {
    if (rec[f.id]) continue
    if (!Object.hasOwn(rec, f.id)) {
      attempt(f.file, () => { throw new Error(`${channel} fills "${f.label}" from a column that the orders do not have.`) }, undefined)
      continue
    }
    // The entry form does not let a person save without it, so a typed order arrives filled in.
    if (context === 'USERINTERFACE') rec[f.id] = 'filled in on the form'
    else return stop('enters', `"${f.label}" is required and ${channel} does not send it`, f.file, true)
  }
  setup.context = context
  for (const s of setup.scripts) {
    if (s.contexts.length && !s.contexts.includes(context)) continue
    watch.started(s.file)
    const error = runScript(s.run, rec, (m) => attempt(s.file, () => { throw new Error(m) }, undefined))
    if (error) return stop('enters', `Script refuses the order: "${error}"`, s.file, true)
  }
  out.entered = true

  if (!setup.workflows.length) rec.orderstatus = 'B'
  let waiting = { why: 'The order is not set to Pending Fulfillment', file: setup.workflows[0]?.file ?? '' }
  for (const w of setup.workflows) {
    let state = w.states[0]
    for (let steps = 0; steps <= w.states.length; steps++) {
      if (state.status) rec.orderstatus = state.status
      const next = state.transitions.find((t) => !t.when || attempt(w.file, () => evaluate(t.when!, rec), false) === true)
      if (!next) {
        if (state.transitions.length)
          waiting = { why: `Waits in "${state.name}" because ${state.transitions.map((t) => t.text).join(' / ')} is not true`, file: w.file }
        break
      }
      state = w.states.find((s) => s.id === next.to)!
    }
  }
  rec.status = `SalesOrd:${rec.orderstatus}`
  if (rec.orderstatus !== 'B') return stop('approved', waiting.why, waiting.file, false)
  out.approved = true

  const missed: string[] = []
  for (const feed of setup.feeds) {
    if (attempt(feed.file, () => evaluate(feed.filter, rec), false) === true) {
      out.sent = true
      return out
    }
    missed.push(...attempt(feed.file, () => unmet(feed.filter, rec), []))
  }
  const seen = missed.some((m) => /location/i.test(m)) ? ` (this order: location ${rec.location || 'blank'})` : ''
  return stop('warehouse', missed.length ? `No feed picks it up: ${missed.join(', ')} is not true${seen}` : 'No feed picks it up', setup.feeds[0]?.file ?? '', false)
}
