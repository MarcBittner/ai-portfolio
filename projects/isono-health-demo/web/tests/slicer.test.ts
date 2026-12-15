import { describe, expect, it } from "vitest";
import { getSlice, PLANES, SliceCache, sliceCount } from "../src/slicer";
import { idx, makeVolume } from "../src/volume";

const vol = makeVolume(7919 * 3, 32);

describe("synthetic volume", () => {
  it("is deterministic per seed and differs between seeds", () => {
    const a = makeVolume(5, 24);
    const b = makeVolume(5, 24);
    const c = makeVolume(6, 24);
    expect(Array.from(a.data)).toEqual(Array.from(b.data));
    expect(Array.from(a.data)).not.toEqual(Array.from(c.data));
  });

  it("is empty at the corners and filled at the centre", () => {
    expect(vol.data[idx(32, 0, 0, 0)]).toBe(0);
    expect(vol.data[idx(32, 16, 16, 16)] ?? 0).toBeGreaterThan(40);
  });
});

describe("slicer", () => {
  it("returns a full-size slice for every plane at the first, middle and last index", () => {
    for (const plane of PLANES) {
      const last = sliceCount(plane, vol.n) - 1;
      for (const i of [0, Math.floor(last / 2), last]) {
        const s = getSlice(vol, plane, i);
        expect(s.plane).toBe(plane);
        expect(s.width).toBe(32);
        expect(s.height).toBe(32);
        expect(s.data.length).toBe(32 * 32);
      }
    }
  });

  it("clamps an out-of-range index", () => {
    expect(getSlice(vol, "axial", 999).index).toBe(31);
    expect(getSlice(vol, "radial", -4).index).toBe(0);
    expect(sliceCount("radial", 32)).toBe(180);
  });

  it("axial, coronal and sagittal read the matching voxels", () => {
    const ax = getSlice(vol, "axial", 10);
    const co = getSlice(vol, "coronal", 10);
    const sa = getSlice(vol, "sagittal", 10);
    expect(ax.data[5 + 32 * 7]).toBe(vol.data[idx(32, 5, 7, 10)]);
    expect(co.data[5 + 32 * 7]).toBe(vol.data[idx(32, 5, 10, 7)]);
    expect(sa.data[5 + 32 * 7]).toBe(vol.data[idx(32, 10, 5, 7)]);
  });

  it("radial at 0 degrees equals the central coronal rows and at 90 degrees the sagittal", () => {
    const c = Math.round(15.5);
    const r0 = getSlice(vol, "radial", 0);
    const co = getSlice(vol, "coronal", c);
    expect(r0.data[9 + 32 * 12]).toBe(co.data[9 + 32 * 12]);
    const r90 = getSlice(vol, "radial", 90);
    const sa = getSlice(vol, "sagittal", c);
    expect(r90.data[9 + 32 * 12]).toBe(sa.data[9 + 32 * 12]);
  });

  it("slices through the centre carry signal and slices outside the body are empty", () => {
    const mid = getSlice(vol, "axial", 16);
    const edge = getSlice(vol, "axial", 0);
    expect(mid.data.some((v) => v > 60)).toBe(true);
    expect(edge.data.every((v) => v === 0)).toBe(true);
  });
});

describe("slice cache", () => {
  it("counts a miss then a hit and evicts the oldest slice", () => {
    const cache = new SliceCache(2);
    cache.get(vol, "axial", 3);
    cache.get(vol, "axial", 3);
    expect([cache.misses, cache.hits]).toEqual([1, 1]);
    cache.get(vol, "axial", 4);
    cache.get(vol, "axial", 5);
    cache.get(vol, "axial", 3);
    expect(cache.misses).toBe(4);
  });
});
