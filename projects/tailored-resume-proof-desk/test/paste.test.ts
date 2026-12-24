import { describe, expect, it } from 'vitest'
import { compare, readResume } from '../src/core/paste.ts'

const mine = `Sample Person
Bookkeeper with 4 years in construction

EXPERIENCE
Bookkeeper, roofing contractor, 2021 - present
• Closed the monthly books in QuickBooks and cut
  invoice errors by 30%
• Helped set up payroll for 18 roofers
Accounts Assistant, garden centre, 2019 - 2021
• Matched 200 supplier invoices a month in Excel

SKILLS
QuickBooks, Excel, payroll`

describe('pasted resumes', () => {
  it('finds the jobs, joins wrapped lines and keeps each line under its job', () => {
    const lines = readResume(mine)
    expect(lines.map((l) => l.kind)).toEqual(['summary', 'summary', 'role', 'bullet', 'bullet', 'role', 'bullet', 'skills'])
    expect(lines[3]!.text).toBe('Closed the monthly books in QuickBooks and cut invoice errors by 30%')
    expect(lines[4]!.job).toBe(lines[2]!.job)
    expect(lines[6]!.job).not.toBe(lines[2]!.job)
  })
  it('finds nothing wrong when the two are the same', () => {
    expect(compare(mine, mine).filter((l) => l.findings.length)).toEqual([])
  })
  it('pairs reworded, reordered lines with their source and holds what was added', () => {
    const tailored = mine
      .replace('Helped set up payroll', 'Managed payroll')
      .replace('Matched 200 supplier invoices a month in Excel', 'Matched 200 invoices a month in QuickBooks')
      .replace('• Closed the monthly books in QuickBooks and cut\n  invoice errors by 30%\n', '')
    const held = compare(mine, tailored).filter((l) => l.findings.length)
    expect(held.map((l) => [l.source?.text, l.findings.map((f) => f.code)])).toEqual([
      ['Helped set up payroll for 18 roofers', ['role']],
      ['Matched 200 supplier invoices a month in Excel', ['elsewhere']],
    ])
  })
  it('holds a line that comes from nowhere', () => {
    const held = compare(mine, `${mine}\nExperience\nBookkeeper, roofing contractor, 2021 - present\n- Negotiated leases across Europe`).filter((l) => l.findings.length)
    expect(held).toMatchObject([{ source: null, findings: [{ code: 'nowhere' }] }])
  })
  it('reads two full 20,000 character pastes fast enough to type in the second', () => {
    const paste = (verb: string) => `Experience\nClerk, shop, 2020 - 2021\n${Array.from({ length: 380 }, (_, i) => `- ${verb} ${i} different orders for ward${i} in Excel`).join('\n')}`
    compare(paste('Handled'), paste('Processed'))
    const start = performance.now()
    compare(paste('Handled'), `${paste('Processed')} and`)
    expect(performance.now() - start).toBeLessThan(400)
  })
  it('works on plain lines with no headings at all', () => {
    expect(compare('Sold 40 cars a month', 'Sold 60 cars a month')[0]!.findings).toHaveLength(1)
  })
})
