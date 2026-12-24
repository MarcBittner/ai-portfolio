import type { Case, Item, Verdict } from './api'

const day = (d: string) => new Date(`${d}T12:00:00Z`)
const fmt = (o: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat('en-GB', { ...o, timeZone: 'UTC' })
export const long = (d: string) => fmt({ weekday: 'long', day: 'numeric', month: 'long' }).format(day(d)).replace(',', '')
export const short = (d: string) => fmt({ weekday: 'short', day: 'numeric', month: 'short' }).format(day(d)).replace(',', '')
export const dayNumber = (d: string) => Math.floor(day(d).getTime() / 86_400_000)
export const fromNumber = (n: number) => new Date(n * 86_400_000).toISOString().slice(0, 10)

export const things = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`
export const sentence = (t: string) => `${t[0]!.toUpperCase()}${t.slice(1)}.`
export const isDay = (d: string) => /^\d{4}-\d\d-\d\d$/.test(d) && !Number.isNaN(day(d).getTime())

export function stateWord(i: Item): string {
  return { open: 'Not changed', denied: 'File disagrees', waiting: 'Still waiting', clear: 'Clear', kept: 'Stays as it is' }[i.state]
}

export type Next =
  | { do: 'mark'; keys: string[]; on: string; label: string; why: string }
  | { do: 'after'; label: string; why: string }
  | { do: 'move'; to: string; label: string; why: string }
  | { do: 'files'; label: string; why: string }
  | { do: 'plan'; label: string; why: string }

/** The one step that brings the reader closer to a yes. */
export function nextStep(c: Case, v: Verdict, sampleOn: string | null): Next {
  const own = v.items.filter(i => !i.finding.follows && i.finding.level !== 'cleanup')
  const denied = own.filter(i => i.state === 'denied')
  if (denied.length) {
    const on = fromNumber(dayNumber(c.later_on!) + 1)
    return { do: 'mark', keys: denied.map(i => i.finding.key), on,
      label: `Correct the ${denied.length} missed, on ${short(on)}`,
      why: `${things(denied.length, 'change was', 'changes were')} marked as done, but the new files still show the old server.` }
  }
  const open = own.filter(i => i.state === 'open')
  if (open.length) {
    const on = c.later_on && c.later_on > c.start ? c.later_on : c.start
    return { do: 'mark', keys: open.map(i => i.finding.key), on, label: `Mark all ${open.length} as changed on ${short(on)}`,
      why: 'See what is left if every setting is changed on the first day.' }
  }
  if (sampleOn && !c.later_on) {
    return { do: 'after', label: `Load the files from ${short(sampleOn)}`,
      why: 'So far you have only said it is done. New exports prove it.' }
  }
  if (v.earliest > c.off) {
    return { do: 'move', to: v.earliest, label: `Move the switch-off to ${short(v.earliest)}`,
      why: 'Every setting is changed. What is left is waiting.' }
  }
  if (v.answer === 'unsure') return { do: 'files', label: 'Add the missing files', why: 'A gap in the files is never a yes.' }
  return { do: 'plan', label: 'Download the change plan', why: 'The steps in order, each with its command, its check and the way back.' }
}

export const COMMANDS: Record<string, string> = {
  dhcp: "Export-DhcpServer -ComputerName DC01 -File dhcp.xml",
  gpo: 'Get-GPOReport -All -ReportType Xml -Path gpo.xml',
  zone: 'dnscmd DC01 /ZoneExport corp.example zone.dns',
  nps: 'Export-NpsConfiguration -Path nps.xml',
  firewall: 'show full-configuration (a file of config, edit and set lines)',
  devices: 'A CSV with name, ip, dns1, dns2, radius and any other column',
  roles: 'Get-WindowsFeature | Out-File roles.txt -Width 200',
  fsmo: 'netdom query fsmo > fsmo.txt',
}
