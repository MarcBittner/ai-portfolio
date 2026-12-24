import { beforeAll, describe, expect, it } from 'vitest'
import homeCounties from './data/counties.json'
import samples from './data/samples.json'
import { pointsGeoJson } from './export'
import { office, setUpGrid, zone } from './testdata'
import { asSentText, headline, note } from './words'
import { type Decision, filesOf, HOME, knownPositions, listOf, ownLayer, people, review, START, type State, waiting } from './workspace'

beforeAll(setUpGrid)

const run = (part: Partial<State>) => {
  const state = { ...START, ...part }
  const files = filesOf(state).map((f) => review(f, state, zone))
  const list = listOf(files, zone, state.margin)
  return { files, list, tell: list.filter((r) => r.status === 'inside'), left: waiting(files) }
}
const yes: Decision = { status: 'accepted' }

describe('the evacuation list', () => {
  it('starts with the sites already on the map and says how many are missing', () => {
    const r = run({})
    expect(r.list).toHaveLength(14)
    expect([r.tell.length, people(r.tell), r.left]).toEqual([6, 426, 23])
  })
  it('grows only by accepted files, never twice for one ID', () => {
    const r = run({ decisions: { care: yes, clinics: yes } })
    expect([r.tell.length, people(r.tell), r.left]).toEqual([12, 655, 11])
    expect(new Set(r.list.map((x) => x.id)).size).toBe(r.list.length)
  })
  it('ends with one held site less when a person confirms the datum of the water sites', () => {
    const done = { care: yes, clinics: yes, shelters: yes, water: yes }
    const open = run({ resent: true, decisions: done })
    const told = run({ resent: true, decisions: { ...done, water: { ...yes, confirmed: 'NAD27:minus' } } })
    expect([open.tell.length, open.list.filter((x) => x.status === 'held').length, open.left]).toEqual([17, 2, 0])
    expect([told.tell.length, told.list.filter((x) => x.status === 'held').length]).toEqual([18, 1])
  })
  it('tells more sites when the margin grows', () => {
    expect(run({ margin: 300 }).tell.length).toBeGreaterThan(run({}).tell.length)
  })
  it('counts nothing from a file that was returned', () => {
    expect(run({ decisions: { shelters: { status: 'returned' } } }).list).toHaveLength(14)
  })
  it('uses the county outlines of us-atlas unchanged', () => {
    expect(homeCounties.length).toBe(11)
    expect(HOME.flat(2).length).toBe(office.flat(2).length)
  })
})

describe('what the screen says', () => {
  it('names who would be missed when the clinics are loaded as sent', () => {
    const clinics = run({}).files[1]
    expect(headline(clinics).title).toMatch(/95\u00a0m off/)
    expect(asSentText(clinics)).toBe(
      'Eastfield Dialysis and Orchard Road Clinic would not be told to leave (62 people). Hilltop Infusion Center would be told for nothing.',
    )
  })
  it('writes a note with the facts of the file', () => {
    expect(note(run({}).files[2])).toMatch(/4 known sites are 2\d\d\u00a0m to 7\d\d\u00a0m off/)
  })
  it('exports corrected degrees and names what was left out', () => {
    const care = run({}).files[0]
    const out = JSON.parse(pointsGeoJson(care.placed, care.check.best!))
    expect(out.features).toHaveLength(8)
    expect(out.left_out).toHaveLength(1)
    const home = out.features.find((f: { id: string }) => f.id === 'CH-02').geometry.coordinates
    const truth = samples.known.find((k) => k.id === 'CH-02')!
    expect(home[0]).toBeCloseTo(truth.lon, 3)
    expect(home[1]).toBeCloseTo(truth.lat, 3)
  })
})

describe('the reader’s own file', () => {
  it('uses the known positions that come with it', () => {
    const text = 'id,lon,lat\na,-122.3,40.5\nb,-122.31,40.51\nc,-122.32,40.52'
    const own = { text, known: text, county: '06089', countyName: 'Shasta', area: HOME }
    const r = run({ own: [{ ...own, key: 'own-1', title: 'Mine' }] })
    expect(r.files[4].check.best!.compared).toBe(3)
    expect(r.files[4].check.fits).toHaveLength(1)
  })
  it('refuses known positions in feet', () => {
    expect(() => knownPositions('id,x,y\na,6500000,1900000')).toThrow(/degrees/)
    expect(() => ownLayer({ text: '', known: '', county: '', countyName: '', area: HOME })).toThrow(/empty/)
  })
})
