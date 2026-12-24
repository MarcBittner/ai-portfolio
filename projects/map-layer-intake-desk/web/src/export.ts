import type { Placed, Score } from './diagnose'
import { readingText } from './words'
import type { ListRow } from './workspace'

const STATUS = { inside: 'Tell to leave', close: 'Too close to call', held: 'Held', outside: 'Outside the zone' }

/** A cell for a CSV; a leading formula sign is defused because these files are opened in spreadsheets. */
export function csvCell(v: unknown): string {
  const s = String(v ?? '')
  const safe = /^[=+@\t\r]|^-(?!\d+(\.\d+)?$)/.test(s) ? `'${s}` : s
  return /[",\n]/.test(safe) ? `"${safe.replace(/"/g, '""')}"` : safe
}

export function listCsv(rows: ListRow[], margin: number): string {
  const head = ['id', 'name', 'people', 'decision', 'reason', 'source', 'longitude', 'latitude', 'margin_m']
  const body = rows.map((r) => [
    r.id,
    r.name,
    r.people,
    STATUS[r.status],
    r.why,
    r.source,
    r.at?.[0].toFixed(6),
    r.at?.[1].toFixed(6),
    margin,
  ])
  return [head, ...body].map((r) => r.map(csvCell).join(',')).join('\r\n') + '\r\n'
}

/** The points of one file in degrees, as RFC 7946 asks. Held points are left out and named in `left_out`. */
export function pointsGeoJson(placed: Placed[], score: Score, fits: Score[] = []): string {
  const good = placed.filter((p) => p.at && p.status !== 'held')
  return JSON.stringify(
    {
      type: 'FeatureCollection',
      read_as: readingText(score.reading),
      also_fits: fits.filter((s) => s !== score).map((s) => readingText(s.reading)),
      left_out: placed.filter((p) => p.status === 'held').map((p) => ({ id: p.row.id, why: p.why })),
      features: good.map((p) => ({
        type: 'Feature',
        id: p.row.id,
        properties: { name: p.row.name, people: p.row.people, plus_minus_m: Math.round(p.plusMinus) },
        geometry: { type: 'Point', coordinates: p.at!.map((v) => Number(v.toFixed(7))) },
      })),
    },
    null,
    1,
  )
}

export function download(name: string, type: string, text: string): void {
  const url = URL.createObjectURL(new Blob([text], { type }))
  const a = document.createElement('a')
  a.href = url
  a.download = name
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

export { STATUS }
