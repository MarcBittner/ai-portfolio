import { beforeAll, describe, expect, it } from 'vitest'
import answers from './data/answers.json'
import samples from './data/samples.json'
import { check, compare, type Known, type Layer, outcome, settle } from './diagnose'
import type { Shape } from './geo'
import { parse } from './parse'
import { county, office, setUpGrid, zone } from './testdata'

beforeAll(setUpGrid)

const known: Known[] = samples.known.map((k) => ({ id: k.id, at: [k.lon, k.lat] }))
const layer = (text: string, area = office, controls = known): Layer => ({ ...parse(text), area, areaName: 'the area', controls })
const place = (l: Layer, margin = 0, reading?: string, only = false) =>
  settle(l, check(l), zone, margin, reading, only)
const ids = (rows: { row: { id: string }; status: string }[], status: string) =>
  rows.filter((r) => r.status === status).map((r) => r.row.id)
const truth = answers.sites as Record<string, { lon: number; lat: number; metres: number; asNad27: number }>

describe('the rule for one point, by hand', () => {
  it('calls a point inside, outside or too close, with the uncertainty on both sides of the edge', () => {
    expect(outcome(-6, 5, 0)).toBe('inside')
    expect(outcome(-5, 5, 0)).toBe('close')
    expect(outcome(5, 5, 0)).toBe('close')
    expect(outcome(6, 5, 0)).toBe('outside')
  })
  it('moves the line outward by the margin', () => {
    expect(outcome(90, 5, 100)).toBe('inside')
    expect(outcome(97, 5, 100)).toBe('close')
    expect(outcome(106, 5, 100)).toBe('outside')
  })
})

describe('the four office files', () => {
  it('sees through a label that says degrees when the numbers are State Plane feet', () => {
    const l = layer(samples.care)
    const c = check(l)
    expect(c.kind).toBe('mislabelled')
    expect(c.best!.reading.key).toBe('2225')
    expect(c.best!.inArea).toBe(8)
    const rows = place(l)
    expect(ids(rows, 'held')).toEqual(['CH-06'])
    expect(rows.find((r) => r.row.id === 'CH-06')!.why).toMatch(/km outside/)
    expect(ids(rows, 'inside')).toEqual(['CH-01', 'CH-04', 'CH-09'])
    expect(ids(rows, 'known')).toEqual(['CH-02', 'CH-05', 'CH-08'])
  })

  it('finds NAD27 in points that look right, and changes who is told', () => {
    const l = layer(samples.clinics)
    const c = check(l)
    expect(c.kind).toBe('identified')
    expect(c.best!.reading.key).toBe('NAD27')
    expect(c.best!.shift).toBeLessThan(5)
    expect(c.asSent!.shift).toBeGreaterThan(90)
    expect(c.asSent!.shift).toBeLessThan(100)
    const wrong = compare(l, c.asSent, place(l), zone, 0)
    expect(wrong.missed.map((r) => r.id)).toEqual(['CL-03', 'CL-04'])
    expect(wrong.needless.map((r) => r.id)).toEqual(['CL-05'])
    expect(ids(place(l), 'inside')).toEqual(['CL-03', 'CL-04', 'CL-09'])
  })

  it('does not repair scattered geocodes, and accepts the corrected file', () => {
    const c = check(layer(samples.shelters))
    expect(c.kind).toBe('scattered')
    expect(c.fits).toEqual([])
    expect(place(layer(samples.shelters))).toEqual([])
    const again = layer(samples.sheltersResent)
    expect(check(again).best!.reading.key).toBe('NAD83')
    expect(ids(place(again), 'inside')).toEqual(['SH-04', 'SH-06'])
  })

  it('holds only the site whose answer depends on the open question', () => {
    const l = layer(samples.water)
    const c = check(l)
    expect(c.kind).toBe('unsettled')
    expect(c.fits.map((f) => f.reading.key)).toEqual(['NAD83:minus', 'NAD27:minus'])
    const rows = place(l)
    expect(ids(rows, 'held')).toEqual(['WS-03'])
    expect(ids(rows, 'inside')).toEqual(['WS-01', 'WS-02', 'WS-06'])
  })
  it('settles the held site when a person confirms one reading', () => {
    const l = layer(samples.water)
    expect(ids(place(l, 0, 'NAD27:minus', true), 'inside')).toContain('WS-03')
    expect(ids(place(l, 0, 'NAD83:minus', true), 'outside')).toContain('WS-03')
  })
  it('asks again when the margin moves the line', () => {
    // 49 m outside as NAD83, 34 m inside as NAD27: with 100 m of margin both readings say the same.
    expect(ids(place(layer(samples.water), 100), 'held')).toEqual([])
  })

  it('agrees with the true position of each new facility, worked out apart from this code', () => {
    for (const text of [samples.care, samples.clinics, samples.sheltersResent, samples.water])
      for (const r of place(layer(text)))
        if (r.status === 'inside' || r.status === 'outside')
          expect(r.status, r.row.id).toBe(truth[r.row.id].metres < 0 ? 'inside' : 'outside')
  })
})

describe('other files', () => {
  const csv = (rows: string[]) => ['id,longitude,latitude', ...rows].join('\n')
  const three = ['CH-02', 'CL-01', 'SH-02']
  const moved = (east: number) => three.map((id, i) => `${id},${truth[id].lon + east},${truth[id].lat + i * 1e-7}`)

  it('passes a file that is what it says', () => {
    const features = known.map((k) => ({ type: 'Feature', id: k.id, properties: {}, geometry: { type: 'Point', coordinates: k.at } }))
    expect(check(layer(JSON.stringify({ type: 'FeatureCollection', features }))).kind).toBe('as-labelled')
  })
  it('reports a common shift that no known system explains', () => {
    const c = check(layer(csv(moved(0.005)))) // 0.005 degrees of longitude at 40.4 N is about 425 m
    expect(c.kind).toBe('shifted')
    expect(c.nearest!.shift).toBeGreaterThan(300)
  })
  it('does not trust two known positions', () => {
    expect(check(layer(csv(moved(0).slice(0, 2)))).kind).toBe('unsettled')
  })
  it('says when the points land nowhere near the area', () => {
    expect(check(layer(csv(['a,10,50', 'b,11,51']))).kind).toBe('nowhere')
  })
  it('holds both records that share an ID', () => {
    const rows = place(layer(csv([...moved(0), 'A1,-122.3,40.5', 'a1,-122.2,40.3'])))
    expect(ids(rows, 'held')).toEqual(['A1', 'a1'])
  })
  it('counts readings that agree within 5 m as one: NAD27 in Marion County, Indiana', () => {
    const marion: Shape = county('18097')
    const c = check(layer(csv(['a,-86.15,39.77', 'b,-86.16,39.77']), marion, []))
    expect(c.fits.map((f) => f.reading.key)).toEqual(['NAD83'])
  })
  it('works in another state: Texas Central feet without a label, in Travis County', () => {
    // Computed with PROJ from -97.74, 30.27 (EPSG:2277).
    const c = check(layer('id,x,y\na,3115180.857,10071476.985', county('48453'), []))
    expect(c.fits.map((f) => f.reading.key)).toContain('2277')
  })
})
