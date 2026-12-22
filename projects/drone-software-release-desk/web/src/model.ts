export type Drone = { id: string; hardware: string; unit: string; firmware: string; battery: number; armed: boolean; inFlight: boolean; link: number }
export type Readiness = { drone: Drone; blockers: string[] }
export type Release = { version: string; notes: string; hardware: string[]; minBattery: number; unitTests: boolean; simFlight: boolean; benchTest: boolean }
export type Rollout = { id: number; version: string; state: 'RUNNING' | 'HALTED' | 'COMPLETE'; stage: string }
export type Order = { droneId: string; stage: string; status: string; detail: string }
export type Snapshot = { fleet: Readiness[]; releases: Release[]; selectedVersion: string; rollout: Rollout | null; orders: Order[]; audit: { id: number; at: number; message: string }[] }

export type Status = { text: string; tone: 'ok' | 'hold' | 'bad' | 'wait' }

export function statusOf(r: Readiness, selected: string, order?: Order): Status {
  if (order?.status === 'SENT') return { text: `Sent (${order.stage}), waiting for self-test`, tone: 'wait' }
  if (order?.status === 'ROLLED BACK') return { text: `Rolled back: ${order.detail}`, tone: 'bad' }
  if (r.drone.firmware === selected) return { text: `On ${selected}`, tone: 'ok' }
  if (r.blockers.length) return { text: `Hold: ${r.blockers.join('; ')}`, tone: 'hold' }
  return { text: 'Ready to update', tone: 'ok' }
}

export const flightState = (d: Drone) => (d.inFlight ? 'Flying' : d.armed ? 'Armed' : 'On ground')
