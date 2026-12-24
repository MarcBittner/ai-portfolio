import { describe, expect, it } from 'vitest'
import { csvCell } from './export'
import { cells, parse } from './parse'

describe('files as people send them', () => {
  it('reads quotes, semicolons, tabs, thousands separators and Windows line ends', () => {
    expect(cells('a,b\r\n"x, ""y""","1\n2"\r\n')).toEqual([['a', 'b'], ['x, "y"', '1\n2']])
    expect(parse('ID;Easting;Northing\n7;"6,507,657.5";1977729').rows[0]).toMatchObject({ id: '7', x: 6507657.5, y: 1977729 })
    expect(parse('Site ID\tLat\tLong\nA\t40.1\t-122.2').rows[0]).toMatchObject({ id: 'A', x: -122.2, y: 40.1 })
  })
  it('skips lines without coordinates and says which', () => {
    const p = parse('id,lat,lon\na,40,-122\nb,,\nc,N/A,-122')
    expect(p.rows).toHaveLength(1)
    expect(p.skipped).toEqual(['line 3: no usable coordinates', 'line 4: no usable coordinates'])
  })
  it('takes the label from GeoJSON and ArcGIS JSON', () => {
    const point = { type: 'Feature', properties: { name: 'x' }, geometry: { type: 'Point', coordinates: [1, 2] } }
    const line = { type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates: [[1, 2], [3, 4]] } }
    const crs = { type: 'name', properties: { name: 'urn:ogc:def:crs:EPSG::2225' } }
    expect(parse(JSON.stringify({ type: 'FeatureCollection', features: [point] })).label.key).toBe('NAD83')
    const p = parse(JSON.stringify({ type: 'FeatureCollection', crs, features: [point, line] }))
    expect(p.label.key).toBe('2225')
    expect(p.skipped).toEqual(['feature 2: LineString, not a point'])
    const esri = { spatialReference: { wkid: 102100, latestWkid: 3857 }, features: [{ attributes: { OBJECTID: 4 }, geometry: { x: 1, y: 2 } }] }
    expect(parse(JSON.stringify(esri))).toMatchObject({ format: 'ArcGIS JSON', label: { key: '3857' }, rows: [{ id: '4' }] })
  })
  it.each([
    ['', /empty/],
    ['{"type": "Feat', /cut off/],
    ['[1,2]', /not a GeoJSON/],
    ['{"a":1}', /features/],
    ['null,hello\n1,2', /first line needs a column/],
    ['id,lat,lon\na,x,y', /No usable points/],
    ['{"features":[null, 3]}', /No usable points/],
    ['id,lat,lon\n' + 'a,40,-122\n'.repeat(5001), /limit here is 5000/],
    ['x'.repeat(2_000_001), /larger than 2 MB/],
  ])('refuses bad input with a sentence (%#)', (text, message) => {
    expect(() => parse(text)).toThrow(message)
  })
  it('writes no formula into a CSV cell', () => {
    expect(csvCell('=HYPERLINK("x")')).toBe('"\'=HYPERLINK(""x"")"')
    expect(csvCell('-122.5')).toBe('-122.5')
    expect(csvCell('-1+2')).toBe("'-1+2")
  })
})
