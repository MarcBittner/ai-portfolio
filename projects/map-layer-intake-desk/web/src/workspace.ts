import homeCounties from './data/counties.json'
import samples from './data/samples.json'
import { type Check, check, compare, edgeKm, edgeText, type Known, type Layer, outcome, type Placed, settle } from './diagnose'
import { edgeDistance, type LonLat, type Shape } from './geo'
import { parse } from './parse'

export interface Decision {
  status: 'accepted' | 'returned'
  /** Set when a person confirmed one of several readings that fit. */
  confirmed?: string
}
export interface OwnFile {
  key: string
  title: string
  text: string
  county: string
  countyName: string
  area: Shape
  known: string
}
export interface State {
  open: string
  margin: number
  decisions: Record<string, Decision>
  resent: boolean
  own: OwnFile[]
}
export const START: State = { open: 'care', margin: 0, decisions: {}, resent: false, own: [] }

export interface OfficeFile {
  key: string
  title: string
  sender: string
  layer: Layer
  own: boolean
  canResend: boolean
}

export interface KnownSite extends Known {
  name: string
  people: number
}
export const KNOWN: KnownSite[] = samples.known.map((k) => ({
  id: k.id,
  name: k.name,
  people: k.people,
  at: [k.lon, k.lat],
}))
/** The sites already on the map were surveyed; this is the uncertainty they are given, in metres. */
export const KNOWN_PLUS_MINUS = 5

export const HOME: Shape = homeCounties
  .filter((c) => ['06089', '06103'].includes(c.id))
  .flatMap((c) => c.shape as unknown as Shape)
const HOME_NAME = 'Shasta and Tehama counties'

const sample = (text: string): Layer => ({ ...parse(text), area: HOME, areaName: HOME_NAME, controls: KNOWN })
const layers = {
  care: sample(samples.care),
  clinics: sample(samples.clinics),
  shelters: sample(samples.shelters),
  sheltersResent: sample(samples.sheltersResent),
  water: sample(samples.water),
}

export function knownPositions(text: string): Known[] {
  if (text.trim() === '') return []
  const rows = parse(text).rows
  if (rows.some((r) => Math.abs(r.x) > 180 || Math.abs(r.y) > 90))
    throw new Error('Known positions must be WGS 84 or NAD83 longitude and latitude in degrees.')
  return rows.map((r) => ({ id: r.id, at: [r.x, r.y] as LonLat }))
}

export function ownLayer(o: Omit<OwnFile, 'key' | 'title'>): Layer {
  return { ...parse(o.text), area: o.area, areaName: o.countyName, controls: knownPositions(o.known) }
}

const ownCache = new WeakMap<OwnFile, Layer>()
function ownOf(o: OwnFile): Layer {
  if (!ownCache.has(o)) ownCache.set(o, ownLayer(o))
  return ownCache.get(o)!
}

export function filesOf(state: State): OfficeFile[] {
  const office = (key: string, title: string, sender: string, layer: Layer, canResend = false) => ({
    key,
    title,
    sender,
    layer,
    own: false,
    canResend,
  })
  return [
    office('care', 'Care homes', 'Social services office', layers.care),
    office('clinics', 'Clinics', 'County health office', layers.clinics),
    office('shelters', 'Shelters', 'Volunteer desk', state.resent ? layers.sheltersResent : layers.shelters, !state.resent),
    office('water', 'Water sites', 'Water district', layers.water),
    ...state.own.map((o) => ({
      key: o.key,
      title: o.title,
      sender: o.countyName,
      layer: ownOf(o),
      own: true,
      canResend: false,
    })),
  ]
}

const checks = new WeakMap<Layer, Check>()
export function checkOnce(layer: Layer): Check {
  if (!checks.has(layer)) checks.set(layer, check(layer))
  return checks.get(layer)!
}

export interface Reviewed extends OfficeFile {
  check: Check
  placed: Placed[]
  wrong: ReturnType<typeof compare>
  decision?: Decision
  /** Kilometres to the zone when the whole file lies too far away for this list, else null. */
  far: number | null
}

/** Beyond this many metres the exercise zone says nothing about a file. */
const FAR = 5000

export function review(file: OfficeFile, state: State, zone: Shape): Reviewed {
  const c = checkOnce(file.layer)
  const decision = state.decisions[file.key]
  const placed = settle(file.layer, c, zone, state.margin, decision?.confirmed, !!decision?.confirmed)
  const measured = placed.filter((p) => p.metres !== null)
  const nearest = measured.length ? measured.reduce((a, b) => (b.metres! < a.metres! ? b : a)) : null
  const far = file.own && nearest && nearest.metres! > FAR ? edgeKm(nearest.at!, zone) : null
  return { ...file, check: c, placed, wrong: compare(file.layer, c.asSent, placed, zone, state.margin), decision, far }
}

/** Every file, with a site held when its ID is already on the list from somewhere else. */
export function reviewAll(state: State, zone: Shape): Reviewed[] {
  const taken = new Map(KNOWN.map((k) => [k.id.toLowerCase(), 'the sites already on the map']))
  return filesOf(state).map((file) => {
    const f = review(file, state, zone)
    if (f.far !== null) return f
    const placed = f.placed.map((p): Placed => {
      const from = p.row.noId || p.status === 'known' ? undefined : taken.get(p.row.id.toLowerCase())
      return from ? { ...p, status: 'held', why: `The ID ${p.row.id} is already used in ${from}. Check whether it is the same site.` } : p
    })
    if (f.decision?.status === 'accepted')
      for (const p of placed) if (!p.row.noId && !taken.has(p.row.id.toLowerCase())) taken.set(p.row.id.toLowerCase(), `the file ${f.title}`)
    return { ...f, placed }
  })
}

export interface ListRow {
  id: string
  name: string
  people: number | null
  at: LonLat | null
  status: 'inside' | 'close' | 'held' | 'outside'
  why: string
  source: string
}

const RANK = { inside: 0, close: 1, held: 2, outside: 3 }

/** Everything that may be said about who has to leave: sites already on the map, and the files accepted so far. */
export function listOf(files: Reviewed[], zone: Shape, margin: number): ListRow[] {
  const rows: ListRow[] = KNOWN.map((k) => {
    const d = edgeDistance(k.at, zone)
    const where = `${edgeText(d, KNOWN_PLUS_MINUS)}.`
    const status = outcome(d, KNOWN_PLUS_MINUS, margin)
    return { id: k.id, name: k.name, people: k.people, at: k.at, status, why: where, source: 'Already on the map' }
  })
  for (const f of files) {
    if (f.decision?.status !== 'accepted' || f.far !== null) continue
    const mine = f.placed.filter((p) => p.status !== 'known')
    for (const p of mine)
      rows.push({
        id: p.row.id,
        name: p.row.name,
        people: p.row.people,
        at: p.at,
        status: p.status as ListRow['status'],
        why: p.why,
        source: f.title,
      })
  }
  return rows.sort((a, b) => RANK[a.status] - RANK[b.status])
}

export const people = (rows: { people: number | null }[]): number => rows.reduce((n, r) => n + (r.people ?? 0), 0)

/** New sites in files nobody has accepted yet. */
export const waiting = (files: Reviewed[]): number =>
  files
    .filter((f) => f.decision?.status !== 'accepted' && f.far === null)
    .reduce((n, f) => {
      const ids = new Set(f.layer.controls.map((k) => k.id.toLowerCase()))
      return n + f.layer.rows.filter((r) => !ids.has(r.id.toLowerCase())).length
    }, 0)

const STORE = 'map-layer-intake-desk'
export function load(): State {
  try {
    const saved = JSON.parse(sessionStorage.getItem(STORE) ?? 'null') as State | null
    if (!saved) return START
    const state = { ...START, ...saved }
    const files = filesOf(state)
    return files.some((f) => f.key === state.open) ? state : { ...state, open: 'care' }
  } catch {
    return START
  }
}
export function save(state: State): void {
  try {
    sessionStorage.setItem(STORE, JSON.stringify(state))
  } catch {
    // A full or blocked store only costs the visitor the reload.
  }
}
