import L from 'leaflet'
import { useEffect, useRef } from 'react'
import { feature } from 'topojson-client'
import type { GeometryCollection, Topology } from 'topojson-specification'
import states from 'us-atlas/states-10m.json'
import land from 'world-atlas/land-110m.json'
import counties from './data/counties.json'
import type { Placed } from './diagnose'
import { farDistance, type LonLat, type Shape } from './geo'
import type { Study } from './study'
import type { KnownSite } from './workspace'

export type View = 'sent' | 'read'
export interface Focus {
  at: LonLat
  nonce: number
}
interface Props {
  study: Study
  known: KnownSite[]
  placed: Placed[]
  sent: (LonLat | null)[]
  names: string[]
  area: Shape
  /** A visitor's own file: the outline of its county is drawn, because the base map has none there. */
  own: boolean
  view: View
  focus: Focus | null
  label: string
}

const flip = (c: LonLat): [number, number] => [c[1], c[0]]
const poly = (s: Shape) => s.map((p) => p.map((r) => r.map(flip)))
/** Lets a coast that crosses the date line run on past 180 degrees instead of back across the whole map. */
function unwrap(ring: LonLat[]): LonLat[] {
  let turn = 0
  return ring.map(([lon, lat], i) => {
    if (i > 0) {
      const step = lon - ring[i - 1][0]
      if (step > 180) turn -= 360
      if (step < -180) turn += 360
    }
    return [lon + turn, lat]
  })
}

/** Above this many points the shapes give way to plain circles, which a canvas draws quickly. */
const MANY = 400

function mark(kind: string, title: string, at: LonLat, label?: string): L.Marker {
  const icon = L.divIcon({ className: `pin pin-${kind}`, html: '<span></span>', iconSize: [18, 18] })
  // The tables hold every fact a dot holds, so the dots stay out of the tab order.
  return L.marker(flip(at), { icon, keyboard: false, alt: title }).bindTooltip(label ?? title, {
    direction: kind === 'ghost' ? 'bottom' : 'top',
    offset: [0, kind === 'ghost' ? 8 : -8],
    permanent: !!label,
  })
}

export function MapView({ study, known, placed, sent, names, area, own, view, focus, label }: Props) {
  const box = useRef<HTMLDivElement>(null)
  const map = useRef<L.Map | null>(null)
  const dots = useRef<L.LayerGroup | null>(null)

  useEffect(() => {
    const canvas = L.canvas({ padding: 0.3 })
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const m = L.map(box.current!, {
      renderer: canvas,
      zoomSnap: 0.5,
      minZoom: 1,
      maxZoom: 18,
      zoomAnimation: !still,
      fadeAnimation: !still,
      attributionControl: true,
    })
    // A canvas layer cannot be added before the map has a view.
    m.fitBounds(L.polygon(poly(study.zone)).getBounds(), { animate: false })
    m.attributionControl.setPrefix('<a href="https://leafletjs.com">Leaflet</a>')
    m.attributionControl.addAttribution('Roads, river, counties: US Census Bureau. Zone and facilities: invented')
    L.control.scale({ position: 'topright', imperial: true, metric: true }).addTo(m)
    const quiet = { interactive: false }
    const world = feature(land as unknown as Topology<{ land: GeometryCollection }>, (land as unknown as Topology<{ land: GeometryCollection }>).objects.land)
    const rings = world.features.flatMap((f) => (f.geometry as GeoJSON.MultiPolygon).coordinates) as Shape
    L.polygon(rings.map((p) => p.map((r) => unwrap(r).map(flip))), { ...quiet, stroke: false, fillColor: '#f4f3ee', fillOpacity: 1 }).addTo(m)
    const topo = states as unknown as Topology<{ states: GeometryCollection }>
    L.geoJSON(feature(topo, topo.objects.states), {
      ...quiet,
      style: { color: '#9aa6a8', weight: 0.7, fill: false },
    }).addTo(m)
    for (const c of counties)
      L.polygon(poly(c.shape as unknown as Shape), {
        ...quiet,
        color: '#7d8b8e',
        weight: 1,
        dashArray: '6 3',
        fillColor: ['06089', '06103'].includes(c.id) ? '#fdfdfa' : '#f4f3ee',
        fillOpacity: 1,
      }).addTo(m)
    const local = L.polyline(study.local.map((r) => r.map(flip)), { ...quiet, color: '#c3c9c6', weight: 1 })
    L.polygon(poly(study.zone), { ...quiet, color: '#a83b12', weight: 2, fillColor: '#f0a35e', fillOpacity: 0.26 }).addTo(m)
    L.polyline(study.main.map((r) => r.c.map(flip)), { ...quiet, color: '#8c9693', weight: 2 }).addTo(m)
    L.polygon(poly(study.river), { ...quiet, color: '#4d8fae', weight: 1, fillColor: '#8fc3db', fillOpacity: 1 }).addTo(m)
    const detail = () => (m.getZoom() >= 12 ? local.addTo(m) : local.remove())
    m.on('zoomend', detail)
    dots.current = L.layerGroup().addTo(m)
    map.current = m
    const resize = new ResizeObserver(() => m.invalidateSize())
    resize.observe(box.current!)
    return () => {
      resize.disconnect()
      m.remove()
    }
  }, [study])

  useEffect(() => {
    const m = map.current!
    const group = dots.current!
    group.clearLayers()
    if (own) group.addLayer(L.polygon(poly(area), { interactive: false, color: '#7d8b8e', weight: 1.5, dashArray: '6 3', fillColor: '#fdfdfa', fillOpacity: 1 }))
    for (const k of known) group.addLayer(mark('known', `${k.name} (already on the map)`, k.at))
    const many = placed.length + sent.length > MANY
    const draw = (kind: string, title: string, at: LonLat) =>
      group.addLayer(
        many
          ? L.circleMarker(flip(at), { radius: 4, color: '#103b4c', weight: 1, fillColor: kind === 'inside' ? '#a83b12' : '#fff', fillOpacity: 0.9 }).bindTooltip(title)
          : mark(kind, title, at),
      )
    const near = (p: LonLat) => !!focus && Math.hypot(p[0] - focus.at[0], p[1] - focus.at[1]) < 1e-9
    const shown: LonLat[] = []
    if (view === 'sent' || placed.length === 0)
      sent.forEach((p, i) => {
        if (!p) return
        draw('sent', `${names[i]} (as sent)`, p)
        shown.push(p)
      })
    else
      placed.forEach((p, i) => {
        if (!p.at) return
        const from = sent[i]
        if (from && !many) {
          const step = farDistance(from, p.at)
          if (step > 5 && step < 5000) {
            group.addLayer(mark('ghost', `${p.row.name} (as sent)`, from, near(p.at) ? 'As sent' : undefined))
            group.addLayer(L.polyline([flip(from), flip(p.at)], { color: '#103b4c', weight: 1.5, dashArray: '3 3', interactive: false }))
          }
        }
        if (near(p.at)) group.addLayer(mark(p.status, `${p.row.name}: ${p.why}`, p.at, p.row.name))
        else draw(p.status, `${p.row.name}: ${p.why}`, p.at)
        if (p.status !== 'held' || p.metres !== null) shown.push(p.at)
      })
    if (focus) {
      m.setView(flip(focus.at), 16.5, { animate: false })
      return
    }
    // Outlines belong in the frame, so that dots in the wrong place are seen to be far from it.
    const frame = L.latLngBounds(area.flat(2).length > 0 && view === 'sent' && shown.some((p) => farDistance(p, area[0][0][0]) > 500_000) ? area.flat(2).map(flip) : [])
    const all = L.latLngBounds(shown.map(flip))
    if (frame.isValid() || (own && view === 'read')) all.extend(L.latLngBounds(area.flat(2).map(flip)))
    if (all.isValid()) m.fitBounds(all.pad(0.06), { animate: false, maxZoom: 14 })
    else m.fitBounds(L.polygon(poly(study.zone)).getBounds(), { animate: false })
  }, [study, known, placed, sent, names, area, own, view, focus])

  return <div ref={box} className="map" role="region" aria-label={label} />
}
