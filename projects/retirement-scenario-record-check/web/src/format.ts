export const money = (n: number) => `$${Math.round(n).toLocaleString('en-US')}`
export const day = (iso: string) =>
  new Date(`${iso}T00:00:00Z`).toLocaleDateString('en-US', { timeZone: 'UTC', year: 'numeric', month: 'short', day: 'numeric' })
export const span = (months: number) => `${Math.floor(months / 12)} years ${months % 12} months`

/** The three milestone dates, without repeats, filled out with later years. */
export function defaultDates(m: { earliest: string; unreduced: string; at62: string }): string[] {
  const dates = [...new Set([m.earliest, m.unreduced, m.at62])].sort()
  while (dates.length < 3) {
    const last = dates[dates.length - 1]
    const next = `${Number(last.slice(0, 4)) + 1}${last.slice(4)}`
    dates.push(next.replace('-02-29', '-02-28'))
  }
  return dates
}
