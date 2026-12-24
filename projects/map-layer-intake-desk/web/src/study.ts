import type { LonLat, Ring, Shape } from './geo'
import { loadGrid } from './readings'

export interface Study {
  zone: Shape
  river: Shape
  main: { n: string; c: LonLat[] }[]
  local: LonLat[][]
}

async function get(name: string): Promise<Response> {
  const r = await fetch(`/data/${name}`)
  if (!r.ok) throw new Error(`${name} answered ${r.status}`)
  return r
}

export async function loadStudy(): Promise<Study> {
  const [study, grid] = await Promise.all([
    get('study.json').then((r) => r.json()),
    get('nadcon.bin').then((r) => r.arrayBuffer()),
  ])
  loadGrid(grid)
  const river = study.river.type === 'Polygon' ? [study.river.coordinates] : study.river.coordinates
  return { zone: [study.zone.coordinates as Ring[]], river, main: study.main, local: study.local }
}
