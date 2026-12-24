import { labelFor } from './readings'

export interface Row {
  id: string
  name: string
  people: number | null
  x: number
  y: number
  /** The file gave no ID, so `id` only says where the row stands. */
  noId?: true
}
export interface Parsed {
  format: string
  label: { key: string | null; text: string }
  rows: Row[]
  /** Lines that hold no usable point, each with the reason. */
  skipped: string[]
}

export const MAX_ROWS = 5000
export const MAX_BYTES = 2_000_000

const COLUMNS = {
  x: ['longitude', 'long', 'lon', 'lng', 'x', 'easting', 'pointx', 'xcoord'],
  y: ['latitude', 'lat', 'y', 'northing', 'pointy', 'ycoord'],
  id: ['id', 'facilityid', 'siteid', 'site', 'code', 'objectid', 'fid'],
  name: ['name', 'facilityname', 'facility', 'sitename', 'title'],
  people: ['people', 'beds', 'population', 'residents', 'capacity'],
}
const norm = (s: string) => s.toLowerCase().replace(/[^a-z0-9]/g, '')

function find(keys: string[], wanted: string[]): string | undefined {
  for (const w of wanted) {
    const hit = keys.find((k) => norm(k) === w)
    if (hit !== undefined) return hit
  }
}

function number(v: unknown): number {
  if (typeof v === 'number') return v
  const s = String(v ?? '').trim()
  const plain = /^-?\d{1,3}(,\d{3})+(\.\d+)?$/.test(s) ? s.replace(/,/g, '') : s
  return /^[-+]?(\d+\.?\d*|\.\d+)(e[-+]?\d+)?$/i.test(plain) ? Number(plain) : NaN
}

/** Cells of a delimited text, with quotes, doubled quotes and line breaks inside quotes. */
export function cells(text: string): string[][] {
  const first = text.split(/\r?\n/, 1)[0]
  const delimiter = ['\t', ';', ','].find((d) => first.includes(d)) ?? ','
  const rows: string[][] = []
  let row: string[] = []
  let cell = ''
  let quoted = false
  for (let i = 0; i < text.length; i++) {
    const c = text[i]
    if (quoted) {
      if (c === '"' && text[i + 1] === '"') cell += text[++i]
      else if (c === '"') quoted = false
      else cell += c
    } else if (c === '"' && cell === '') quoted = true
    else if (c === delimiter) {
      row.push(cell)
      cell = ''
    } else if (c === '\n') {
      rows.push([...row, cell])
      row = []
      cell = ''
    } else if (c !== '\r') cell += c
  }
  if (cell !== '' || row.length) rows.push([...row, cell])
  return rows.filter((r) => r.some((c) => c.trim() !== ''))
}

type Bag = Record<string, unknown>

function collect(items: { bag: Bag; x: unknown; y: unknown; at: string; bad?: string }[]) {
  const rows: Row[] = []
  const skipped: string[] = []
  for (const { bag, x, y, at, bad } of items) {
    const keys = Object.keys(bag)
    const pick = (field: 'id' | 'name' | 'people') => bag[find(keys, COLUMNS[field]) ?? '']
    const point = { x: number(x), y: number(y) }
    if (bad || !Number.isFinite(point.x) || !Number.isFinite(point.y)) {
      skipped.push(`${at}: ${bad ?? 'no usable coordinates'}`)
      continue
    }
    const given = String(pick('id') ?? '').trim()
    const id = given || at
    const people = number(pick('people'))
    rows.push({ id, name: String(pick('name') ?? '').trim() || id, people: Number.isFinite(people) ? people : null, ...point, ...(given ? {} : { noId: true as const }) })
  }
  return { rows, skipped }
}

function finish(format: string, label: Parsed['label'], found: { rows: Row[]; skipped: string[] }): Parsed {
  if (found.rows.length === 0)
    throw new Error(`No usable points in this file. ${found.skipped.slice(0, 3).join('. ')}`.trim())
  if (found.rows.length > MAX_ROWS)
    throw new Error(`This file has ${found.rows.length} points. The limit here is ${MAX_ROWS}.`)
  return { format, label, ...found }
}

const isObject = (v: unknown): v is Bag => typeof v === 'object' && v !== null && !Array.isArray(v)

/** Reads a CSV with a header line, a GeoJSON file, or the JSON an ArcGIS feature service returns. */
export function parse(source: string): Parsed {
  const text = source.replace(/^\uFEFF/, '').trim()
  if (text === '') throw new Error('The file is empty.')
  if (text.length > MAX_BYTES) throw new Error('The file is larger than 2 MB.')
  if (!/^[{[]/.test(text)) return parseTable(text)
  let data: unknown
  try {
    data = JSON.parse(text)
  } catch {
    throw new Error('This starts like JSON but is not complete JSON. Was the end cut off?')
  }
  if (!isObject(data)) throw new Error('This JSON is not a GeoJSON or ArcGIS feature set.')
  const features = Array.isArray(data.features) ? data.features : data.type === 'Feature' ? [data] : null
  if (!features) throw new Error('This JSON has no "features" list, so it is not a GeoJSON or ArcGIS feature set.')
  const ref = data.spatialReference
  const esri = isObject(ref) || 'geometryType' in data || (isObject(features[0]) && 'attributes' in features[0])
  const items = features.map((f, i) => {
    const at = `feature ${i + 1}`
    if (!isObject(f)) return { bag: {}, x: null, y: null, at, bad: 'not a feature' }
    const g = isObject(f.geometry) ? f.geometry : {}
    if (esri) return { bag: isObject(f.attributes) ? f.attributes : {}, x: g.x, y: g.y, at }
    const c = Array.isArray(g.coordinates) ? g.coordinates : []
    const bag: Bag = { ...(f.id === undefined ? {} : { id: f.id }), ...(isObject(f.properties) ? f.properties : {}) }
    return { bag, x: c[0], y: c[1], at, bad: g.type === 'Point' ? undefined : `${g.type ?? 'no geometry'}, not a point` }
  })
  if (esri) {
    const code = isObject(ref) ? number(ref.latestWkid ?? ref.wkid) : NaN
    return finish('ArcGIS JSON', labelFor(Number.isFinite(code) ? code : null), collect(items))
  }
  const named = isObject(data.crs) && isObject(data.crs.properties) ? String(data.crs.properties.name ?? '') : ''
  const code = /CRS84/.test(named) || named === '' ? 4326 : number(/(\d+)\s*$/.exec(named)?.[1])
  return finish('GeoJSON', labelFor(Number.isFinite(code) ? code : null), collect(items))
}

function parseTable(text: string): Parsed {
  const [header, ...body] = cells(text)
  const x = find(header, COLUMNS.x)
  const y = find(header, COLUMNS.y)
  if (!x || !y)
    throw new Error(
      'The first line needs a column for each coordinate, such as "longitude" and "latitude" or "x" and "y".',
    )
  const items = body.map((r, i) => {
    const bag = Object.fromEntries(header.map((h, j) => [h, r[j] ?? '']))
    return { bag, x: bag[x], y: bag[y], at: `line ${i + 2}` }
  })
  return finish('CSV', labelFor(null), collect(items))
}
