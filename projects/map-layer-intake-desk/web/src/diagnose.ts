import { edgeDistance, farDistance, inside, type LonLat, median, offset, type Shape } from './geo'
import type { Parsed, Row } from './parse'
import { type Reading, readingsFor, systemReading } from './readings'

export interface Known {
  id: string
  at: LonLat
}
export interface Layer extends Parsed {
  area: Shape
  areaName: string
  controls: Known[]
}

/** The limits of the rule, in metres. The screen and the README quote them from here. */
export const LIMITS = {
  /** The county outline is simplified, so a point may lie this far outside it. */
  areaSlack: 2000,
  /** Share of points that must land in the area. */
  share: 0.8,
  /** Known positions needed before an offset counts as evidence. */
  controls: 3,
  /** Largest common offset and largest scatter that still count as a match. */
  match: 15,
  /** Readings that put every point this close together count as one. */
  same: 5,
  /** Smallest uncertainty claimed for any position. */
  floor: 5,
}

export interface Score {
  reading: Reading
  at: (LonLat | null)[]
  inArea: number
  /** Offsets from the known positions: how many, their common part, and what is left around it. */
  compared: number
  shift: number
  scatter: number
  /** Metres from the known position, by row number. */
  off: Map<number, number>
  fits: boolean
}

export type Kind =
  | 'as-labelled'
  | 'identified'
  | 'mislabelled'
  | 'unsettled'
  | 'shifted'
  | 'scattered'
  | 'nowhere'

export interface Check {
  kind: Kind
  /** The numbers exactly as the file presents them. */
  asSent: Score | null
  fits: Score[]
  best: Score | null
  /** When nothing fits: the reading that comes closest to the known positions. */
  nearest: Score | null
  tried: Score[]
}

function inArea(p: LonLat, area: Shape): boolean {
  return inside(p, area) || edgeDistance(p, area) <= LIMITS.areaSlack
}

function score(layer: Layer, reading: Reading, controls: Map<string, LonLat>): Score {
  const at = layer.rows.map((r) => reading.toNad83(r.x, r.y))
  const offs: [number, number][] = []
  const off = new Map<number, number>()
  layer.rows.forEach((r, i) => {
    const truth = controls.get(r.id.trim().toLowerCase())
    const p = at[i]
    if (!truth || !p) return
    const d = offset(truth, p)
    offs.push(d)
    off.set(i, Math.hypot(...d))
  })
  const centre = [median(offs.map((o) => o[0])), median(offs.map((o) => o[1]))]
  const shift = Math.hypot(centre[0], centre[1])
  const scatter = median(offs.map((o) => Math.hypot(o[0] - centre[0], o[1] - centre[1])))
  const landed = at.filter((p) => p && inArea(p, layer.area)).length
  const enough = offs.length >= LIMITS.controls
  const fits =
    landed >= LIMITS.share * layer.rows.length && (!enough || (shift <= LIMITS.match && scatter <= LIMITS.match))
  return { reading, at, inArea: landed, compared: offs.length, shift, scatter, off, fits }
}

/** The largest distance between two readings of the same rows, over the rows that land in the area. */
export function apart(a: Score, b: Score, area: Shape): number {
  let most = 0
  a.at.forEach((p, i) => {
    const q = b.at[i]
    if (p && q && inArea(p, area)) most = Math.max(most, Math.hypot(...offset(p, q)))
  })
  return most
}

export const measured = (s: Score): boolean => s.compared >= LIMITS.controls

export function check(layer: Layer): Check {
  const controls = new Map(layer.controls.map((k) => [k.id.trim().toLowerCase(), k.at]))
  const readings = readingsFor(layer.rows, layer.area)
  const label = layer.label.key
  // A label can name a system of another state, or a projected one for numbers in degrees. A map would still follow it.
  if (label && /^\d+$/.test(label) && !readings.some((r) => r.key === label)) readings.push(systemReading(label))
  const tried = readings.map((r) => score(layer, r, controls))
  // Without a usable label a map takes degrees as they stand; feet and metres it cannot place at all.
  const asSent = tried.find((s) => s.reading.key === (label ?? 'NAD83')) ?? null
  const order = (s: Score) => (s === asSent ? -1 : measured(s) ? s.shift : 0)
  const candidates = tried.filter((s) => s.fits).sort((a, b) => order(a) - order(b))
  const fits: Score[] = []
  for (const c of candidates) if (!fits.some((f) => apart(f, c, layer.area) <= LIMITS.same)) fits.push(c)
  const best = fits[0] ?? null
  const plausible = tried.filter((s) => s.inArea >= LIMITS.share * layer.rows.length && measured(s))
  const nearest = best ? null : (plausible.sort((a, b) => a.scatter + a.shift - b.scatter - b.shift)[0] ?? null)
  let kind: Kind
  if (!best) kind = !nearest ? 'nowhere' : nearest.scatter <= LIMITS.match ? 'shifted' : 'scattered'
  else if (fits.length > 1) kind = 'unsettled'
  else if (best === asSent && label) kind = 'as-labelled'
  else kind = label ? 'mislabelled' : 'identified'
  return { kind, asSent, fits, best, nearest, tried }
}

/** How far a position may be wrong: what was measured against known positions, or the match limit if nothing was. */
export function uncertainty(s: Score): number {
  return measured(s) ? Math.max(LIMITS.floor, s.shift + 2 * s.scatter) : LIMITS.match
}

export type Side = 'inside' | 'close' | 'outside'

/** `metres` is the distance to the zone edge, negative inside. The margin moves the line outward. */
export function outcome(metres: number, plusMinus: number, margin: number): Side {
  if (metres - margin < -plusMinus) return 'inside'
  return metres - margin > plusMinus ? 'outside' : 'close'
}

export interface Placed {
  row: Row
  at: LonLat | null
  /** Metres to the zone edge, negative inside. */
  metres: number | null
  plusMinus: number
  status: Side | 'known' | 'held'
  why: string
}

/** Metres for reading: kilometres from ten up. The space does not break. */
export function length(n: number): string {
  const v = Math.abs(n)
  return (v < 9999.5 ? `${Math.round(v).toLocaleString('en-US')} m` : `${Math.round(v / 1000).toLocaleString('en-US')} km`).replace(' ', '\u00a0')
}
const m = length

export function edgeText(metres: number, plusMinus: number): string {
  return `${m(metres)} ${metres < 0 ? 'inside' : 'outside'} the edge, give or take ${m(plusMinus)}`
}

/**
 * Decide each row. Without `key` the best fitting reading is used, and a row is held when another fitting
 * reading would decide it differently. `only` means a person has confirmed `key`, so the others no longer count.
 */
export function settle(layer: Layer, c: Check, zone: Shape, margin: number, key?: string, only = false): Placed[] {
  const main = key ? c.tried.find((s) => s.reading.key === key) : c.best
  if (!main) return []
  const rivals = only || !main.fits ? [] : c.fits.filter((f) => f !== main)
  const knownIds = new Set(layer.controls.map((k) => k.id.trim().toLowerCase()))
  const count = new Map<string, number>()
  for (const r of layer.rows) count.set(r.id.trim().toLowerCase(), (count.get(r.id.trim().toLowerCase()) ?? 0) + 1)
  const plusMinus = uncertainty(main)
  return layer.rows.map((row, i): Placed => {
    const at = main.at[i]
    const id = row.id.trim().toLowerCase()
    const base = { row, at, metres: null, plusMinus }
    if (count.get(id)! > 1) return { ...base, status: 'held', why: `The ID ${row.id} is in this file ${count.get(id)} times.` }
    if (knownIds.has(id)) {
      const far = main.off.get(i)
      return { ...base, status: 'known', why: far === undefined ? 'Not placed in this reading.' : `${m(far)} from its known position.` }
    }
    if (!at) return { ...base, status: 'held', why: 'These numbers are no place on Earth in this reading.' }
    if (!inArea(at, layer.area)) {
      const far = edgeKm(at, layer.area)
      return { ...base, status: 'held', why: `Lands ${far.toLocaleString('en-US')} km outside ${layer.areaName}. Likely a typing error.` }
    }
    const metres = edgeDistance(at, zone)
    const status = outcome(metres, plusMinus, margin)
    for (const rival of rivals) {
      const q = rival.at[i]
      const other = q ? edgeDistance(q, zone) : null
      const verdict = other === null ? null : outcome(other, uncertainty(rival), margin)
      if (verdict !== status)
        return {
          ...base,
          metres,
          status: 'held',
          why:
            `${edgeText(metres, plusMinus)} as ${main.reading.name}` +
            (other === null ? ', no place on Earth' : `; ${edgeText(other, uncertainty(rival))}`) +
            ` as ${rival.reading.name}.`,
        }
    }
    return { ...base, metres, status, why: `${edgeText(metres, plusMinus)}.` }
  })
}

/** Kilometres from a point to the nearest corner of the area outline. Whole numbers are enough here. */
export function edgeKm(p: LonLat, area: Shape): number {
  let best = Infinity
  for (const polygon of area) for (const q of polygon[0]) best = Math.min(best, farDistance(p, q))
  return Math.max(1, Math.round(best / 1000))
}

/** What goes wrong when the file is drawn as sent and each dot is believed: who is missed, who is told for nothing. */
export function compare(layer: Layer, asSent: Score | null, placed: Placed[], zone: Shape, margin: number) {
  const missed: Row[] = []
  const needless: Row[] = []
  layer.rows.forEach((row, i) => {
    const p = asSent?.at[i]
    const shown = !!p && edgeDistance(p, zone) < margin
    if (placed[i]?.status === 'inside' && !shown) missed.push(row)
    if (placed[i]?.status === 'outside' && shown) needless.push(row)
  })
  return { missed, needless }
}
