export type LonLat = [number, number]
export type Ring = LonLat[]
/** Polygons as GeoJSON nests them: polygon, ring, point. */
export type Shape = Ring[][]

const A = 6378137
const E2 = 0.00669438002290 // GRS80

/** Metres per degree at a latitude, on the GRS80 ellipsoid. */
export function perDegree(lat: number): { lon: number; lat: number } {
  const rad = Math.PI / 180
  const w = Math.sqrt(1 - E2 * Math.sin(lat * rad) ** 2)
  return { lon: (A / w) * Math.cos(lat * rad) * rad, lat: ((A * (1 - E2)) / w ** 3) * rad }
}

/** East and north from a to b in metres. Good to well under a metre over the few hundred metres it decides on. */
export function offset(a: LonLat, b: LonLat): [number, number] {
  const k = perDegree((a[1] + b[1]) / 2)
  return [(b[0] - a[0]) * k.lon, (b[1] - a[1]) * k.lat]
}

/** Great-circle distance in metres, for points that are far apart. */
export function farDistance(a: LonLat, b: LonLat): number {
  const r = Math.PI / 180
  const h =
    Math.sin(((b[1] - a[1]) * r) / 2) ** 2 +
    Math.cos(a[1] * r) * Math.cos(b[1] * r) * Math.sin(((b[0] - a[0]) * r) / 2) ** 2
  return 2 * 6371008.8 * Math.asin(Math.min(1, Math.sqrt(h)))
}

export function inside([x, y]: LonLat, shape: Shape): boolean {
  let within = false
  for (const polygon of shape)
    for (const ring of polygon)
      for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
        const [xi, yi] = ring[i]
        const [xj, yj] = ring[j]
        if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) within = !within
      }
  return within
}

/** Metres to the edge of a shape: negative inside, positive outside. */
export function edgeDistance(p: LonLat, shape: Shape): number {
  const k = perDegree(p[1])
  let best = Infinity
  for (const polygon of shape)
    for (const ring of polygon)
      for (let i = 1; i < ring.length; i++) {
        const ax = (ring[i - 1][0] - p[0]) * k.lon
        const ay = (ring[i - 1][1] - p[1]) * k.lat
        const dx = (ring[i][0] - p[0]) * k.lon - ax
        const dy = (ring[i][1] - p[1]) * k.lat - ay
        const len = dx * dx + dy * dy
        const t = len === 0 ? 0 : Math.max(0, Math.min(1, -(ax * dx + ay * dy) / len))
        best = Math.min(best, (ax + t * dx) ** 2 + (ay + t * dy) ** 2)
      }
  return Math.sqrt(best) * (inside(p, shape) ? -1 : 1)
}

export function median(values: number[]): number {
  const s = [...values].sort((a, b) => a - b)
  const m = s.length >> 1
  return s.length === 0 ? NaN : s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2
}
