import { readFileSync } from 'node:fs'
import { feature } from 'topojson-client'
import type { GeometryCollection, Topology } from 'topojson-specification'
import counties from 'us-atlas/counties-10m.json'
import type { Ring, Shape } from './geo'
import { loadGrid } from './readings'

const read = (name: string) => readFileSync(`public/data/${name}`)

export function setUpGrid() {
  const b = read('nadcon.bin')
  loadGrid(b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength) as ArrayBuffer)
}
export const zone: Shape = [JSON.parse(read('study.json').toString()).zone.coordinates as Ring[]]

export function county(fips: string): Shape {
  const topo = counties as unknown as Topology<{ counties: GeometryCollection }>
  const all = feature(topo, topo.objects.counties).features
  const g = all.find((f) => f.id === fips)!.geometry
  return (g.type === 'Polygon' ? [g.coordinates] : (g as GeoJSON.MultiPolygon).coordinates) as Shape
}
export const office: Shape = [...county('06089'), ...county('06103')]
