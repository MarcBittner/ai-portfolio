import { describe, expect, it } from 'vitest'
import { status, summary, type Program, type Result } from './model'

const program = { name: 'Bike', pilotDevices: 400, launchDevices: 120000 } as Program

describe('client summary', () => {
  it('names only the failed checks and what to change', () => {
    const result = { ready: false, gates: [
      { name: 'Keeps up', passed: true, finding: '', change: '' },
      { name: 'Totals stay exact', passed: false, finding: '', change: 'Turn on skip repeats.' },
    ] } as unknown as Result
    expect(summary(program, result)).toBe('Bike: not ready to go from 400 to 120,000 devices. Totals stay exact: no. Turn on skip repeats.')
    expect(status(result)).toBe('Not ready')
    expect(status(null)).toBe('Not tested')
  })
})
