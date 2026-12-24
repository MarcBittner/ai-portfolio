// Copies the outlines of the two exercise counties and their neighbours out of us-atlas (US Census, public domain):
//   cd web && node ../tools/build_counties.mjs
import { readFileSync, writeFileSync } from 'node:fs'
import { createRequire } from 'node:module'

const require = createRequire(new URL('../web/package.json', import.meta.url))
const { feature } = require('topojson-client')
const topo = JSON.parse(readFileSync(require.resolve('us-atlas/counties-10m.json')))
const wanted = ['06089', '06103', '06007', '06021', '06035', '06045', '06049', '06063', '06093', '06105', '06023']
const out = feature(topo, topo.objects.counties).features
  .filter((f) => wanted.includes(f.id))
  .map((f) => ({
    id: f.id,
    name: f.properties.name,
    shape: f.geometry.type === 'Polygon' ? [f.geometry.coordinates] : f.geometry.coordinates,
  }))
writeFileSync(new URL('../web/src/data/counties.json', import.meta.url), JSON.stringify(out))
