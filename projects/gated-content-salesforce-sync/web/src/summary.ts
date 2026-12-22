import type { Sponsorship } from './types'

export function headline(sponsorships: Sponsorship[]): string {
  const stuck = sponsorships.reduce((n, s) => n + s.stuck, 0)
  if (stuck === 0) return 'Every captured lead is in Salesforce.'
  return `${stuck} ${stuck === 1 ? 'lead was' : 'leads were'} captured on the site but never reached Salesforce.`
}

export function advice(s: Sponsorship): string {
  if (s.state === 'goal met') return 'Delivered in full.'
  if (s.state === 'on pace') return 'On pace.'
  if (s.state === 'behind: tickets') return `Closing ${s.stuck} ${s.stuck === 1 ? 'ticket' : 'tickets'} puts it back on pace. No new readers needed.`
  return `${s.expected - s.delivered - s.stuck} short even with every ticket closed. It needs promotion.`
}
