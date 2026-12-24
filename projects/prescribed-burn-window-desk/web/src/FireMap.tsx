import { Alert, Box } from "@mui/material";
import { useEffect, useRef, useState } from "react";
import type { Receptor } from "../../server/rules";
import type { UnitDay } from "./api";

declare global { interface Window { $arcgis?: { import(m: string[]): Promise<any[]> } } }

const FILL = { in: [27, 94, 32], smoke: [138, 75, 0], out: [163, 21, 21] } as const;

async function sdk() {
  for (let i = 0; !window.$arcgis; i++) {
    if (i > 100) throw new Error("not loaded");
    await new Promise((r) => setTimeout(r, 100));
  }
  return window.$arcgis.import(["@arcgis/core/Map.js", "@arcgis/core/views/MapView.js", "@arcgis/core/Graphic.js", "@arcgis/core/layers/GraphicsLayer.js"]);
}

type Props = { units: UnitDay[]; receptors: Receptor[]; selected: string; onSelect: (id: string) => void };

export default function FireMap({ units, receptors, selected, onSelect }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const [ctx, setCtx] = useState<{ view: any; layer: any; Graphic: any }>();
  const [failed, setFailed] = useState(false);
  const pick = useRef(onSelect);
  pick.current = onSelect;

  useEffect(() => {
    let view: any;
    let gone = false;
    sdk().then(([ArcMap, MapView, Graphic, GraphicsLayer]) => {
      if (gone) return;
      const layer = new GraphicsLayer();
      view = new MapView({ container: box.current, map: new ArcMap({ basemap: "osm", layers: [layer] }), center: [-105.12, 39.04], zoom: 11 });
      view.navigation.mouseWheelZoomEnabled = false;
      view.on("click", async (e: unknown) => {
        const hit = await view.hitTest(e);
        const id = hit.results.find((r: any) => r.graphic?.attributes?.id)?.graphic.attributes.id;
        if (id) pick.current(id);
      });
      view.when(() => !gone && setCtx({ view, layer, Graphic }), () => setFailed(true));
    }).catch(() => setFailed(true));
    return () => { gone = true; view?.destroy(); };
  }, []);

  useEffect(() => {
    if (!ctx) return;
    const { layer, Graphic } = ctx;
    layer.removeAll();
    for (const u of units) {
      const [r, g, b] = FILL[u.verdict];
      layer.add(new Graphic({
        attributes: { id: u.id },
        geometry: { type: "point", longitude: u.lon, latitude: u.lat },
        symbol: { type: "simple-marker", color: [r, g, b, 0.9], size: u.id === selected ? 24 : 16, outline: { color: u.id === selected ? "black" : "white", width: 2 } },
      }));
      layer.add(new Graphic({
        geometry: { type: "point", longitude: u.lon, latitude: u.lat },
        symbol: { type: "text", text: u.name, color: "#111", haloColor: "white", haloSize: 2, yoffset: -22, font: { size: 10, weight: "bold" } },
      }));
    }
    for (const s of receptors) {
      layer.add(new Graphic({ geometry: { type: "point", longitude: s.lon, latitude: s.lat }, symbol: { type: "simple-marker", style: "square", color: [20, 60, 140], size: 11, outline: { color: "white", width: 1 } } }));
      layer.add(new Graphic({ geometry: { type: "point", longitude: s.lon, latitude: s.lat }, symbol: { type: "text", text: s.name, color: "#143c8c", haloColor: "white", haloSize: 2, yoffset: 10, font: { size: 9 } } }));
    }
  }, [ctx, units, receptors, selected]);

  return (
    <Box>
      {failed && <Alert severity="info">The map could not load. The table below has the same information.</Alert>}
      <Box ref={box} role="region" aria-label="Map of burn units and smoke-sensitive sites" data-ready={ctx ? "true" : "false"} sx={{ height: { xs: 280, md: 420 }, display: failed ? "none" : "block" }} />
    </Box>
  );
}
