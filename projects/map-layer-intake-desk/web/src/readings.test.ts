import { beforeAll, describe, expect, it } from 'vitest'
import answers from './data/answers.json'
import table from './data/systems.json'
import { edgeDistance, farDistance, inside, median, offset, perDegree, type Shape } from './geo'
import { labelFor, loadGrid, nad27ToNad83, systemReading } from './readings'
import { setUpGrid, zone } from './testdata'

beforeAll(setUpGrid)

describe('against PROJ, a second implementation', () => {
  it('shifts NAD27 to NAD83 within 5 cm at seven places in the lower 48', () => {
    for (const { nad83, nad27 } of answers.shift) {
      const [e, n] = offset(nad27ToNad83(nad27 as [number, number])!, nad83 as [number, number])
      expect(Math.hypot(e, n)).toBeLessThan(0.05)
    }
  })
  it('undoes all 367 projected systems within 10 cm', () => {
    const wrong = answers.projected.filter((a) => {
      const p = systemReading(String(a.code)).toNad83(a.x, a.y)
      return !p || Math.hypot(...offset(p, [a.lon, a.lat])) > 0.1
    })
    expect(wrong).toEqual([])
    expect(answers.projected).toHaveLength(Object.keys(table.systems).length + 1)
    expect(answers.projected).toHaveLength(367)
  })
  it('measures the distance to the zone edge within 20 cm of a UTM measurement near the edge', () => {
    for (const s of Object.values(answers.sites)) {
      const d = edgeDistance([s.lon, s.lat], zone)
      expect(Math.sign(d)).toBe(Math.sign(s.metres))
      if (Math.abs(s.metres) < 100) expect(Math.abs(d - s.metres)).toBeLessThan(0.2)
    }
  })
})

describe('geometry worked out by hand', () => {
  // One hundredth of a degree at 40 N: 1110.35 m north, 853.94 m east (published GRS80 tables).
  const square: Shape = [[[[-100, 40], [-99.99, 40], [-99.99, 40.01], [-100, 40.01], [-100, 40]]]]
  it('knows the length of a degree at 40 north', () => {
    expect(perDegree(40).lat).toBeCloseTo(111035, -1)
    expect(perDegree(40).lon).toBeCloseTo(85394, -1)
  })
  it('gives a negative distance inside and a positive one outside', () => {
    expect(edgeDistance([-99.999, 40.005], square)).toBeCloseTo(-85.4, 0)
    expect(edgeDistance([-100.001, 40.005], square)).toBeCloseTo(85.4, 0)
    expect(inside([-99.995, 40.005], square)).toBe(true)
  })
  it('leaves a hole out of the shape', () => {
    const hole: Shape = [[square[0][0], [[-99.996, 40.004], [-99.994, 40.004], [-99.994, 40.006], [-99.996, 40.006], [-99.996, 40.004]]]]
    expect(inside([-99.995, 40.005], hole)).toBe(false)
  })
  it('has a quarter of the globe between the pole and the equator', () => {
    expect(farDistance([0, 0], [0, 90]) / 1000).toBeCloseTo(10007.5, 0)
    expect(median([5, 1, 9, 3])).toBe(4)
  })
})

describe('labels', () => {
  it('reads the realizations of NAD83 and Esri Web Mercator as the system they stand for', () => {
    expect(labelFor(6415).key).toBe('26941')
    expect(labelFor(6416).key).toBe('2225')
    expect(labelFor(32610).key).toBe('26910')
    expect(labelFor(102100).key).toBe('3857')
    expect(labelFor(4326).key).toBe('NAD83')
    expect(labelFor(27700).key).toBeNull()
  })
  it('refuses a shift grid that was cut off, and points outside it', () => {
    expect(() => loadGrid(new ArrayBuffer(10))).toThrow(/incomplete/)
    expect(nad27ToNad83([10, 50])).toBeNull()
  })
})
