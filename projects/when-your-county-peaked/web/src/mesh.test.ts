/** The graphics card moves the marks; what it is given must agree with the tested shapes. */
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { type Atlas, decode } from "./atlas";
import { buildMesh, colorsOf } from "./mesh";
import { buildScene, frameAt } from "./scene";

const atlas = JSON.parse(readFileSync(new URL("../../src/countypeak/data/atlas.json", import.meta.url), "utf8")) as Atlas;
const model = decode(atlas);

describe("the mesh", () => {
  const scene = buildScene(model, "wide");
  const mesh = buildMesh(model, scene);

  it("holds every county once, each with its own points and triangles", () => {
    expect(mesh.first.length).toBe(3144);
    for (let i = 0; i < 3143; i++) expect(mesh.count[i]).toBeGreaterThanOrEqual(12);
    const vertices = mesh.map.length / 2;
    expect(mesh.triangles.every((v) => v < vertices)).toBe(true);
    const drawn = new Set(Array.from(mesh.triangles, (v) => mesh.owner[v]));
    expect(drawn.size).toBe(3143);
  });

  it("gives the same points as the shapes, at rest and on the way", () => {
    for (const p of [0, 0.5, 1, 1.5, 2]) {
      const frame = frameAt(scene, p, (i) => model.counties[i].now);
      for (const i of [0, 523, 1900, 3142]) {
        const outline = frame.outline(i);
        for (let v = 0; v < mesh.count[i]; v++) {
          const at = mesh.first[i] + v;
          const t1 = frame.t1, t2 = frame.t2;
          for (const axis of [0, 1]) {
            const center = mesh.pile[2 * at + axis] * (1 - t2) + mesh.people[2 * at + axis] * t2;
            const r = scene.layout.radius * (1 - t2) + mesh.radius[at] * t2;
            const dot = center + r * mesh.dir[2 * at + axis];
            const value = mesh.map[2 * at + axis] * (1 - t1) + dot * t1;
            expect(value).toBeCloseTo(outline[2 * v + axis], 2);
          }
        }
      }
    }
  });

  it("colors a county by its census and pales the ones set aside", () => {
    const plain = colorsOf(model, mesh, () => false);
    const faded = colorsOf(model, mesh, (i) => i === 0);
    expect(plain.length).toBe((mesh.map.length / 2) * 3);
    expect(faded[0]).toBeGreaterThan(plain[0]);
    expect(faded[3 * mesh.first[1]]).toBe(plain[3 * mesh.first[1]]);
  });
});
