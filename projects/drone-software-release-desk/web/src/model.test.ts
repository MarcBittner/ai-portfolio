import { describe, expect, it } from 'vitest'
import { flightState, statusOf, type Readiness } from './model'

const r: Readiness = { drone: { id: 'KT-01', hardware: 'rev A', unit: 'u', firmware: '2.3.2', battery: 90, armed: false, inFlight: false, link: 90 }, blockers: [] }

describe('statusOf', () => {
  it('lists hold reasons', () => {
    expect(statusOf({ ...r, blockers: ['in flight', 'battery 20%, needs 50%'] }, '2.4.1').text).toBe('Hold: in flight; battery 20%, needs 50%')
  })
  it('shows an open order before readiness', () => {
    expect(statusOf(r, '2.4.1', { droneId: 'KT-01', stage: 'canary', status: 'SENT', detail: '' }).tone).toBe('wait')
  })
  it('reports the failure that caused a rollback', () => {
    expect(statusOf(r, '2.4.0', { droneId: 'KT-01', stage: 'canary', status: 'ROLLED BACK', detail: 'rollout halted' }).text).toBe('Rolled back: rollout halted')
  })
  it('names flight state', () => {
    expect(flightState({ ...r.drone, inFlight: true, armed: true })).toBe('Flying')
  })
})
