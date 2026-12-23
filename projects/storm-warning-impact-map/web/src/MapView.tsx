import L from "leaflet";
import { useEffect, useRef } from "react";
import type { Ring, State } from "./types";

const COLOR = { normal: "#1b7f4b", action: "#b26a00", flood: "#b3261e" };
const latlng = ([x, y]: [number, number]): [number, number] => [y, x];

interface Props {
  state: State;
  draft: Ring;
  drawing: boolean;
  onPoint: (p: [number, number]) => void;
  onGauge: (id: string) => void;
}

export default function MapView({ state, draft, drawing, onPoint, onGauge }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const map = useRef<L.Map>();
  const layers = useRef(L.layerGroup());
  const click = useRef<(p: [number, number]) => void>(() => {});
  click.current = (p) => drawing && onPoint(p);

  useEffect(() => {
    const m = L.map(box.current!, { zoomSnap: 0.25, attributionControl: false, scrollWheelZoom: false });
    m.fitBounds([[38.6, -96.0], [39.4, -94.65]]);
    L.control.scale({ imperial: true, metric: true }).addTo(m);
    layers.current.addTo(m);
    m.on("click", (e) => click.current([Math.round(e.latlng.lng * 1e4) / 1e4, Math.round(e.latlng.lat * 1e4) / 1e4]));
    map.current = m;
    return () => void m.remove();
  }, []);

  useEffect(() => {
    const g = layers.current;
    g.clearLayers();
    for (const c of state.counties) {
      L.polygon(c.geom.coordinates[0].map(latlng), { color: "#7b8794", weight: 1, fillColor: "#eef1ea", fillOpacity: 1, interactive: false })
        .bindTooltip(c.name, { permanent: true, direction: "center", className: "county" })
        .addTo(g);
    }
    L.polyline(state.river.geom.coordinates.map(latlng), { color: "#2d6fb7", weight: 4, interactive: false }).addTo(g);
    for (const w of state.warnings.filter((w) => w.status === "active")) {
      L.polygon(w.ring.map(latlng), { color: w.hazard === "flood" ? "#0b7a3b" : "#c77700", weight: 2, fillOpacity: 0.3, interactive: false }).addTo(g);
    }
    if (draft.length) {
      L.polygon(draft.map(latlng), { color: "#b3261e", weight: 2, dashArray: "6 4", fillOpacity: 0.12, interactive: false }).addTo(g);
      for (const p of draft) L.circleMarker(latlng(p), { radius: 3, color: "#b3261e", interactive: false }).addTo(g);
    }
    for (const s of state.sites) {
      L.circleMarker(latlng(s.geom.coordinates), { radius: 4, color: "#333", weight: 1, fillColor: "#fff", fillOpacity: 1, bubblingMouseEvents: drawing })
        .bindTooltip(`${s.name} (${s.kind})`)
        .addTo(g);
    }
    for (const gauge of state.gauges) {
      L.circleMarker(latlng(gauge.geom.coordinates), { radius: 8, color: "#fff", weight: 2, fillColor: COLOR[gauge.status], fillOpacity: 1, bubblingMouseEvents: drawing })
        .bindTooltip(`${gauge.name}: ${gauge.stage} ft`)
        .on("click", () => onGauge(gauge.id))
        .addTo(g);
    }
    const c = state.cell;
    L.circle([c.lat, c.lon], { radius: 8000, color: "#6b2d8f", weight: 2, fillOpacity: 0.25, interactive: false })
      .bindTooltip(`Storm cell ${c.gust_mph} mph`, { permanent: true, direction: "bottom" })
      .addTo(g);
  }, [state, draft, drawing, onGauge]);

  return (
    <div
      ref={box}
      className={drawing ? "map drawing" : "map"}
      role="application"
      aria-label="Map of the forecast region. The tables below list the same information."
    />
  );
}
