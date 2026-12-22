export type Design = { partitions: number; consumers: number; batchSize: number; skipDuplicates: boolean; deadLetter: boolean }
export type Gate = { name: string; passed: boolean; finding: string; change: string }
export type Result = {
  design: Design; sent: number; broken: number; redelivered: number; stored: number; duplicates: number; parked: number
  blocked: number; ratePerConsumer: number; capacityPerSecond: number; launchPerSecond: number
  backlogAfterOneHour: number; gates: Gate[]; ready: boolean
}
export type Program = {
  id: string; name: string; client: string; measures: string; pilotDevices: number; launchDevices: number
  secondsBetweenReadings: number; promise: string
}
export type Row = { program: Program; latest: Result | null }

export const PILOT: Design = { partitions: 3, consumers: 1, batchSize: 1, skipDuplicates: false, deadLetter: false }

export const count = (n: number) => n.toLocaleString('en-US')

export const status = (result: Result | null) => (result === null ? 'Not tested' : result.ready ? 'Ready' : 'Not ready')

export function summary(program: Program, result: Result): string {
  const open = result.gates.filter((g) => !g.passed)
  const head = `${program.name}: ${result.ready ? 'ready' : 'not ready'} to go from ${count(program.pilotDevices)} to ${count(program.launchDevices)} devices.`
  if (open.length === 0) return `${head} All three checks passed in the launch-day test.`
  return `${head} ${open.map((g) => `${g.name}: no. ${g.change}`).join(' ')}`
}
