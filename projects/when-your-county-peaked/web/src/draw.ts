/** The same painting with the 2D canvas, for a browser without WebGL 2. Slower while the marks move. */
import { geoIdentity, geoPath } from "d3-geo";
import type { Model } from "./atlas";
import { HAIR, type Mesh, PAPER } from "./mesh";
import type { Painter, View } from "./gl";
import { type Scene } from "./scene";

export function flatPainter(canvas: HTMLCanvasElement, model: Model, scene: Scene, mesh: Mesh): Painter {
  const ctx = canvas.getContext("2d")!;
  const { k, x, y } = scene.fit;
  const borders = new Path2D(geoPath(geoIdentity().scale(k).translate([x, y]))({
    type: "MultiLineString",
    coordinates: model.borders.map((line) => {
      const out: [number, number][] = [];
      for (let i = 0; i < line.length; i += 2) out.push([line[i], line[i + 1]]);
      return out;
    }),
  }) ?? "");
  let colors: Uint8Array = new Uint8Array(mesh.owner.length * 3);
  let ratio = 1;

  return {
    element: canvas,
    resize(width, height, dpr) {
      canvas.width = width * dpr;
      canvas.height = height * dpr;
      ratio = dpr;
    },
    clear() {
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.clearRect(0, 0, canvas.width, canvas.height);
    },
    draw(t1: number, t2: number, view: View, alpha: number) {
      const { radius } = scene.layout;
      const scale = view.scale * ratio;
      ctx.setTransform(scale, 0, 0, scale, view.x * ratio, view.y * ratio);
      ctx.globalAlpha = alpha;
      const at = (v: number, axis: number) => {
        const j = 2 * v + axis;
        const center = mesh.pile[j] + (mesh.people[j] - mesh.pile[j]) * t2;
        const dot = mesh.part[v] ? mesh.middle[j] : center + (radius + (mesh.radius[v] - radius) * t2) * mesh.dir[j];
        return mesh.map[j] + (dot - mesh.map[j]) * t1;
      };
      // A triangle at a time is slow to fill and leaves seams, so each county is filled as its outline.
      model.counties.forEach((county, i) => {
        const start = mesh.first[i];
        ctx.beginPath();
        ctx.moveTo(at(start, 0), at(start, 1));
        for (let v = start + 1; v < start + mesh.count[i]; v++) ctx.lineTo(at(v, 0), at(v, 1));
        ctx.closePath();
        ctx.fillStyle = `rgb(${colors[3 * start]},${colors[3 * start + 1]},${colors[3 * start + 2]})`;
        ctx.fill();
        if (county.shade === 4) {
          ctx.strokeStyle = HAIR;
          ctx.lineWidth = (0.7 - 0.25 * t2) / scale;
          ctx.stroke();
        }
      });
      if (t1 < 1) {
        ctx.globalAlpha = alpha * (1 - t1);
        ctx.strokeStyle = PAPER;
        ctx.lineWidth = 1.3 / scale;
        ctx.stroke(borders);
      }
      ctx.globalAlpha = 1;
    },
    colors(values) { colors = values; },
    dispose() {},
  };
}
