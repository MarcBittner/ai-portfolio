/** The counties as triangles, with what each point needs to become part of a dot. */
import earcut from "earcut";
import { interpolateRgb } from "d3-interpolate";
import { type Model, SHADES } from "./atlas";
import type { Scene } from "./scene";

export const PAPER = "#F6F7F5";
export const HAIR = "#A6A79F";

export type Mesh = {
  /** Per point: place on the map, direction on the dot, dot centers, dot radius by people, and county. */
  map: Float32Array; dir: Float32Array; pile: Float32Array; people: Float32Array; radius: Float32Array;
  owner: Uint16Array;
  /** 1 for a point of a smaller part, which shrinks into the county's middle instead. */
  part: Float32Array; middle: Float32Array;
  /** Where each county's main outline starts, and how many points it has. */
  first: Uint32Array; count: Uint16Array;
  /** Gray counties first, darkest last, so an early peak is never covered. */
  triangles: Uint32Array;
  grayEdges: Uint32Array;
};

export function buildMesh(model: Model, scene: Scene): Mesh {
  const map: number[] = [], dir: number[] = [], pile: number[] = [], people: number[] = [], radius: number[] = [];
  const owner: number[] = [], part: number[] = [], middle: number[] = [];
  const first = new Uint32Array(model.counties.length + 1), count = new Uint16Array(model.counties.length);
  const triangles: number[][] = [[], [], [], [], []];
  const grayEdges: number[] = [];
  const { layout } = scene;

  model.counties.forEach((county, i) => {
    const mark = scene.marks[i];
    const r = Math.sqrt(layout.k * county.now);
    const add = (ring: Float64Array, main: boolean) => {
      const start = owner.length;
      for (let v = 0; v < ring.length / 2; v++) {
        map.push(ring[2 * v], ring[2 * v + 1]);
        dir.push(main ? mark.cos[v] : 0, main ? mark.sin[v] : 0);
        pile.push(layout.pile[2 * i], layout.pile[2 * i + 1]);
        people.push(layout.people[2 * i], layout.people[2 * i + 1]);
        radius.push(r);
        owner.push(i);
        part.push(main ? 0 : 1);
        middle.push(mark.cx, mark.cy);
      }
      for (const v of earcut(ring)) triangles[county.shade].push(start + v);
      if (county.shade === 4) {
        const n = ring.length / 2;
        for (let v = 0; v < n; v++) grayEdges.push(start + v, start + ((v + 1) % n));
      }
    };
    first[i] = owner.length;
    count[i] = mark.ring.length / 2;
    add(mark.ring, true);
    mark.rest.forEach((ring) => add(ring, false));
  });
  first[model.counties.length] = owner.length;

  return {
    map: Float32Array.from(map), dir: Float32Array.from(dir), pile: Float32Array.from(pile),
    people: Float32Array.from(people), radius: Float32Array.from(radius), owner: Uint16Array.from(owner),
    part: Float32Array.from(part), middle: Float32Array.from(middle), first, count,
    triangles: Uint32Array.from([4, 3, 2, 1, 0].flatMap((shade) => triangles[shade])),
    grayEdges: Uint32Array.from(grayEdges),
  };
}

export const rgb = (hex: string) => [1, 3, 5].map((k) => parseInt(hex.slice(k, k + 2), 16));

const SOLID = SHADES.map(rgb);
const PALE = SHADES.map((shade) => interpolateRgb(shade, PAPER)(0.84).match(/\d+/g)!.map(Number));

export function colorsOf(model: Model, mesh: Mesh, faded: (i: number) => boolean): Uint8Array {
  const out = new Uint8Array(mesh.owner.length * 3);
  let last = -1, color = SOLID[0];
  mesh.owner.forEach((i, v) => {
    if (i !== last) {
      last = i;
      color = (faded(i) ? PALE : SOLID)[model.counties[i].shade];
    }
    out.set(color, 3 * v);
  });
  return out;
}
