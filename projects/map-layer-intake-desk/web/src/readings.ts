import proj4 from 'proj4'
import type { LonLat, Shape } from './geo'
import table from './data/systems.json'

/** One way to read the two numbers of a record. */
export interface Reading {
  key: string
  /** Name for a sentence: "NAD27 longitude and latitude". */
  name: string
  /** What the sender did, or nothing when the numbers are read as they stand. */
  slip?: string
  toNad83(x: number, y: number): LonLat | null
}

interface System {
  name: string
  proj4: string
  area: number[]
}
const systems = table.systems as Record<string, System>
const aliases = table.aliases as Record<string, string>

/** NOAA's NADCON grid for the lower 48 states: nodes every quarter degree from 131 W, 50 N. */
const GRID = { west: -131, north: 50, step: 0.25, cols: 273, rows: 121, scale: 0.0002 / 3600 }
let grid: Int16Array | null = null

export function loadGrid(bytes: ArrayBuffer): void {
  if (bytes.byteLength !== GRID.cols * GRID.rows * 4) throw new Error('The NAD27 shift grid is incomplete')
  const view = new DataView(bytes)
  grid = Int16Array.from({ length: bytes.byteLength / 2 }, (_, i) => view.getInt16(i * 2, true))
}

export function nad27ToNad83([lon, lat]: LonLat): LonLat | null {
  if (!grid) throw new Error('The NAD27 shift grid is not loaded')
  const c = (lon - GRID.west) / GRID.step
  const r = (GRID.north - lat) / GRID.step
  if (!(c >= 0 && r >= 0 && c <= GRID.cols - 1 && r <= GRID.rows - 1)) return null
  const c0 = Math.min(Math.floor(c), GRID.cols - 2)
  const r0 = Math.min(Math.floor(r), GRID.rows - 2)
  const at = (band: number) => {
    const v = (row: number, col: number) => grid![band * GRID.cols * GRID.rows + row * GRID.cols + col]
    const fx = c - c0
    const fy = r - r0
    return (
      ((v(r0, c0) * (1 - fx) + v(r0, c0 + 1) * fx) * (1 - fy) +
        (v(r0 + 1, c0) * (1 - fx) + v(r0 + 1, c0 + 1) * fx) * fy) *
      GRID.scale
    )
  }
  return [lon + at(1), lat + at(0)]
}

const onEarth = (lon: number, lat: number): LonLat | null =>
  Number.isFinite(lon) && Number.isFinite(lat) && Math.abs(lon) <= 180 && Math.abs(lat) <= 90 ? [lon, lat] : null

function shifted(p: LonLat | null, datum: string): LonLat | null {
  return p && datum === 'NAD27' ? nad27ToNad83(p) : p
}

const degreeSlips: [string, string | undefined, (x: number, y: number) => LonLat][] = [
  ['', undefined, (x, y) => [x, y]],
  [':swap', 'latitude and longitude are swapped', (x, y) => [y, x]],
  [':minus', 'the minus sign of the longitude is missing', (x, y) => [-Math.abs(x), y]],
  [':swap-minus', 'latitude and longitude are swapped, and the minus sign is missing', (x, y) => [-Math.abs(y), x]],
]

function degreeReadings(): Reading[] {
  return degreeSlips.flatMap(([suffix, slip, order]) =>
    ['NAD83', 'NAD27'].map((datum) => ({
      key: datum + suffix,
      name: `${datum} longitude and latitude`,
      slip,
      toNad83: (x: number, y: number) => shifted(onEarth(...order(x, y)), datum),
    })),
  )
}

function planeReadings(key: string, name: string, definition: string, datum: string): Reading[] {
  // Same ellipsoid on both sides and no datum named, so proj4 only undoes the projection.
  const ellipsoid = /\+(ellps|a|b)=\S+/g
  const flat = proj4(definition, `+proj=longlat ${(definition.match(ellipsoid) ?? []).join(' ')}`)
  const read = (x: number, y: number): LonLat | null => {
    try {
      const [lon, lat] = flat.forward([x, y])
      return shifted(onEarth(lon, lat), datum)
    } catch {
      return null
    }
  }
  return [
    { key, name, toNad83: read },
    { key: `${key}:swap`, name, slip: 'easting and northing are swapped', toNad83: (x, y) => read(y, x) },
  ]
}

const WEB_MERCATOR = '+proj=merc +a=6378137 +b=6378137 +lat_ts=0 +lon_0=0 +x_0=0 +y_0=0 +k=1 +units=m'

export const looksLikeDegrees = (points: { x: number; y: number }[]): boolean =>
  points.filter((p) => Math.abs(p.x) <= 180 && Math.abs(p.y) <= 180).length * 2 >= points.length

/** Every reading worth trying for numbers of this size in this area. */
export function readingsFor(points: { x: number; y: number }[], area: Shape): Reading[] {
  if (looksLikeDegrees(points)) return degreeReadings()
  const flat = area.flat(2)
  const lons = flat.map((p) => p[0])
  const lats = flat.map((p) => p[1])
  const [w, e, s, n] = [Math.min(...lons), Math.max(...lons), Math.min(...lats), Math.max(...lats)]
  const near = Object.entries(systems).filter(
    ([, { area: a }]) => a[0] <= e && a[2] >= w && a[1] <= n && a[3] >= s,
  )
  return [
    ...planeReadings('3857', 'Web Mercator meters', WEB_MERCATOR, 'WGS84'),
    ...near.flatMap(([code, s]) => planeReadings(code, s.name, s.proj4, s.name.slice(0, 5))),
  ]
}

/** One system by its EPSG code, for a check of the whole table. */
export function systemReading(code: string): Reading {
  return code === '3857'
    ? planeReadings('3857', 'Web Mercator meters', WEB_MERCATOR, 'WGS84')[0]
    : planeReadings(code, systems[code].name, systems[code].proj4, systems[code].name.slice(0, 5))[0]
}

/** What a file says about itself. WGS 84 and NAD83 are within about 2 m of each other here and count as one. */
export function labelFor(code: number | null): { key: string | null; text: string } {
  if (code === null) return { key: null, text: 'nothing about its coordinate system' }
  if (code === 4326) return { key: 'NAD83', text: 'WGS 84 longitude and latitude (EPSG:4326)' }
  if (code === 4269) return { key: 'NAD83', text: 'NAD83 longitude and latitude (EPSG:4269)' }
  if (code === 4267) return { key: 'NAD27', text: 'NAD27 longitude and latitude (EPSG:4267)' }
  if ([3857, 102100, 102113, 900913].includes(code)) return { key: '3857', text: `Web Mercator (${code})` }
  const known = systems[code] ? String(code) : aliases[code]
  if (known) return { key: known, text: `${systems[known].name} (EPSG:${code})` }
  return { key: null, text: `system ${code}, which this desk does not know` }
}
