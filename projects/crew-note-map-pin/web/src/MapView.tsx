import type { FeatureCollection } from "geojson";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { useEffect, useRef } from "react";
import type { Areas, Decision, Fix } from "./types";
import { has, overlap } from "./view";

const IMAGERY: L.LatLngBoundsExpression = [[43.9984, -99.662405], [44.0416, -99.577595]];
const COLORS: Record<string, string> = {
  culvert: "#ffffff", bridge: "#ffd166", "pump station": "#9ad1ff", gate: "#e2b6ff",
};
export const PHONE = "#22b8ff";
export const WORDS = "#ffb000";

function paint(areas: Areas, layers: { area: Uint8Array; color: string; alpha: number }[]): string {
  const canvas = document.createElement("canvas");
  canvas.width = areas.cols;
  canvas.height = areas.rows;
  const ctx = canvas.getContext("2d")!;
  for (const { area, color, alpha } of layers) {
    ctx.fillStyle = color;
    ctx.globalAlpha = alpha;
    for (let r = 0; r < areas.rows; r++)
      for (let c = 0; c < areas.cols; c++)
        if (has(area, r * areas.cols + c)) ctx.fillRect(c, r, 1, 1);
  }
  return canvas.toDataURL();
}

type Props = {
  map: FeatureCollection; sample: boolean; decision?: Decision; fix: Fix | null; only: number | null; meant?: string;
  noteKey: string; pick?: (lon: number, lat: number) => void;
};

export function MapView({ map, sample, decision, fix, only, meant, noteKey, pick }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const leaflet = useRef<L.Map>();
  const base = useRef<L.LayerGroup>();
  const top = useRef<L.LayerGroup>();
  const picking = useRef(pick);
  picking.current = pick;

  useEffect(() => {
    const m = L.map(box.current!, { zoomSnap: 0.25, attributionControl: false, minZoom: 8, maxZoom: 19 });
    L.control.scale({ position: "bottomright" }).addTo(m);
    m.setView([44.02, -99.62], 13);
    m.on("click", (e) => picking.current?.(e.latlng.lng, e.latlng.lat));
    base.current = L.layerGroup().addTo(m);
    top.current = L.layerGroup().addTo(m);
    leaflet.current = m;
    const watch = new ResizeObserver(() => m.invalidateSize());
    watch.observe(box.current!);
    return () => { watch.disconnect(); m.remove(); };
  }, []);

  useEffect(() => {
    const g = base.current!;
    g.clearLayers();
    if (sample) L.imageOverlay("/imagery.webp", IMAGERY).addTo(g);
    L.geoJSON(map, {
      filter: (f) => f.geometry.type === "LineString" && (!sample || f.properties?.kind === "road"),
      style: (f) => (f?.properties?.kind === "water" ? { color: "#5aa9d6", weight: 5, opacity: 0.8 }
        : { color: "#f4efe2", weight: 2, opacity: sample ? 0.55 : 1 }),
      onEachFeature: (f, l) => { l.bindTooltip(String(f.properties?.name), { sticky: true }); },
    }).addTo(g);
    leaflet.current!.fitBounds(L.geoJSON(map).getBounds().pad(0.03), { animate: false });
  }, [map, sample]);

  useEffect(() => {
    const m = leaflet.current!, g = top.current!;
    g.clearLayers();
    const areas = decision?.areas;
    if (decision && areas) {
      const live = decision.clauses.filter((c) => !c.useless && !c.dropped);
      const words = overlap(live.filter((c) => c.kind !== "phone").map((c) => areas.masks[c.number]));
      const phone = overlap(live.filter((c) => c.kind === "phone").map((c) => areas.masks[c.number]));
      const one = only === null ? null : overlap([areas.masks[only]]);
      const layers = one ? [{ area: one, color: decision.clauses[only!].kind === "phone" ? PHONE : WORDS, alpha: 0.5 }]
        : [...(words ? [{ area: words, color: WORDS, alpha: 0.5 }] : []), ...(phone ? [{ area: phone, color: PHONE, alpha: 0.45 }] : [])];
      if (layers.length)
        L.imageOverlay(paint(areas, layers), [[areas.south, areas.west], [areas.north, areas.east]], { className: "area" }).addTo(g);
    }
    const could = new Set(decision?.asset ? [] : [...(decision?.could ?? []), ...(decision?.relax.flatMap((r) => r.assets) ?? [])]);
    const crowded = could.size > 6;
    const show: L.LatLng[] = [];
    for (const f of map.features) {
      if (f.geometry.type !== "Point") continue;
      const id = String(f.properties?.id), kind = String(f.properties?.kind);
      const at = L.latLng(f.geometry.coordinates[1], f.geometry.coordinates[0]);
      const set = id === decision?.asset, near = id === decision?.nearest?.id && !set, maybe = could.has(id), right = id === meant;
      const loud = set || near || (maybe && !crowded) || right;
      const dot = L.circleMarker(at, {
        radius: set ? 11 : maybe ? 9 : loud ? 8 : 5, color: right && !set ? "#0b7a4b" : set ? (meant && !right ? "#c42b1c" : "#0b7a4b") : maybe ? "#7a4b00" : near ? "#c42b1c" : "#1d2a22",
        weight: loud ? 4 : 1.5, fillColor: COLORS[kind] ?? "#ffffff", fillOpacity: 1, bubblingMouseEvents: true,
      }).addTo(g);
      const words = [id, set ? (meant && !right ? "wrong pin" : "pin") : "", right && !set ? "the one meant" : "",
        maybe ? "could be this" : "", near ? "nearest pin" : ""].filter(Boolean).join(" · ");
      dot.bindTooltip(loud ? words : `${f.properties?.name ?? id}, ${kind}`, {
        permanent: loud, direction: show.length % 2 ? "bottom" : "top", offset: [0, show.length % 2 ? 10 : -10], className: loud ? "loud" : "",
      });
      if (loud) show.push(at);
    }
    const anchor = decision?.clauses.find((c) => c.anchor?.ids.length === 1)?.anchor?.ids[0];
    const a = map.features.find((f) => anchor && f.geometry.type === "Point" && String(f.properties?.id) === anchor);
    if (a?.geometry.type === "Point") {
      const at = L.latLng(a.geometry.coordinates[1], a.geometry.coordinates[0]);
      if (!show.some((s) => s.equals(at)))
        L.tooltip({ permanent: true, direction: "left", offset: [-8, 0], className: "quiet" }).setLatLng(at)
          .setContent(document.createTextNode(String(a.properties?.name ?? a.properties?.id)) as unknown as HTMLElement).addTo(g);
      show.push(at);
    }
    if (fix) {
      const at = L.latLng(fix.lat, fix.lon);
      L.marker(at, { icon: L.divIcon({ className: "phone", html: "<span></span>", iconSize: [18, 18] }), interactive: false, title: "Phone" }).addTo(g);
      L.tooltip({ permanent: true, direction: "right", offset: [10, 0], className: "loud phone-tip" }).setLatLng(at).setContent("phone").addTo(g);
      show.push(at);
    }
    m.getContainer().dataset.loud = String(show.length);
  }, [map, decision, fix, only, meant]);

  // The view moves when another note opens, not at each answer.
  const ready = Boolean(decision?.areas);
  useEffect(() => {
    if (!decision) return;
    const ids = new Set([decision.asset, decision.nearest?.id, meant, ...decision.could, ...decision.relax.flatMap((r) => r.assets),
      ...decision.clauses.flatMap((c) => (c.anchor?.ids.length === 1 ? c.anchor.ids : []))]);
    const at = map.features.flatMap((f) => (f.geometry.type === "Point" && ids.has(String(f.properties?.id))
      ? [L.latLng(f.geometry.coordinates[1], f.geometry.coordinates[0])] : []));
    if (fix) at.push(L.latLng(fix.lat, fix.lon));
    if (at.length) leaflet.current!.fitBounds(L.latLngBounds(at).pad(0.3), { maxZoom: 15.75, padding: [30, 30], animate: false });
  }, [noteKey, ready, map]);

  // Leaflet adds its own classes to the inner box, so React must not write that one's className again.
  return <div className={pick ? "picking" : ""}><div ref={box} className="map" role="application"
    aria-label="Map of assets, the phone and the areas the note allows" /></div>;
}
