import fs from "node:fs";
import { describe, expect, it } from "vitest";
import { cameraTime } from "./exif";
import { afterAsks, BRIEF, judge, type Photo, type PhotoSet } from "./rules";
import samples from "./samples.json";

type Sample = PhotoSet & { replies: (Photo & { answers: string })[] };
const all = samples as unknown as Sample[];
const set = (id: string) => all.find((s) => s.id === id)!;
const answered = (s: Sample, which: string[]): PhotoSet =>
  ({ ...s, photos: [...s.photos, ...s.replies.filter((r) => which.includes(r.answers)).map((r, i) => ({ ...r, no: s.photos.length + 1 + i }))] });
const codes = (v: ReturnType<typeof judge>) => Object.fromEntries(v.out.map((o) => [o.photo.no, o.faults[0].code]));

describe("the sample photos", () => {
  it("are measured within 4 degrees of the angle they were rendered at", () => {
    for (const s of all) for (const p of [...s.photos, ...s.replies]) {
      const [yaw, pitch] = (p as unknown as { rendered: number[] }).rendered;
      expect(Math.abs(p.m.yaw - yaw), p.url).toBeLessThan(4);
      expect(Math.abs(p.m.pitch - pitch), p.url).toBeLessThan(4);
    }
  });
  it("carry the camera time in the file itself", () => {
    for (const s of all) for (const p of [...s.photos, ...s.replies]) {
      const b = fs.readFileSync("public" + p.url);
      expect(cameraTime(b.buffer.slice(b.byteOffset, b.byteOffset + b.length) as ArrayBuffer)).toBe(p.m.camera);
    }
  });
});

describe("the sample sets, worked out by hand", () => {
  it("2041 looks complete by its typed dates, but proves 9 months; photo 7 closes it", () => {
    const v = judge(set("2041"), BRIEF);
    expect(v).toMatchObject({ state: "ask", gap: { from: "2026-02-14", to: "2026-11-15", months: 9 } });
    expect(v.asks).toEqual([{ kind: "original", no: 7, before: "2025-11-15" }]);
    expect(codes(v)).toEqual({ 6: "print", 7: "typed-only" });
    expect(v.fixes.map((f) => [f.photo.no, f.from, f.to])).toEqual([[3, "left", "right"], [4, "right", "left"]]);
    const done = judge(answered(set("2041"), ["7"]), BRIEF);
    expect(done).toMatchObject({ state: "pay", cents: 700, bonus: true }); // 2 + 3 + 5 = 10 photos
    expect(codes(done)).toEqual({ 6: "print", 7: "same-picture" });
  });
  it("2042 has four unusable photos and is still paid: 11 photos, 7.70", () => {
    const v = judge(set("2042"), BRIEF);
    expect(v).toMatchObject({ state: "pay", cents: 770, asks: [] });
    expect(codes(v)).toEqual({ 3: "dark", 9: "same-picture", 11: "blurred", 13: "many-faces" });
    expect(v.fixes).toMatchObject([{ code: "date", from: "2022-07-10", to: "2021-07-11" }]);
  });
  it("2043 turned 18 seven months ago: nothing to ask, three photos to delete", () => {
    const v = judge(set("2043"), BRIEF);
    expect(v).toMatchObject({ state: "close", openFrom: "2027-05-11", asks: [] });
    expect(v.erase.map((p) => p.no)).toEqual([5, 6, 7]);
  });
  it("2044 is paid with its chat copies, and needs one original without them", () => {
    expect(judge(set("2044"), BRIEF)).toMatchObject({ state: "pay", cents: 560 });
    const strict = { ...BRIEF, chatCopies: false };
    expect(judge(set("2044"), strict).asks).toEqual([{ kind: "original", no: 5, before: "2025-09-05" }]);
    expect(judge(answered(set("2044"), ["5"]), strict).state).toBe("pay");
  });
  it("2045 moves two photos to the trays that lack them, asks for one, and the answer comes after the bonus", () => {
    const v = judge(set("2045"), BRIEF);
    expect(v.asks).toEqual([{ kind: "turn", dirs: ["right", "up", "down"] }]);
    expect(v.fixes).toMatchObject([{ code: "tray", from: "recent", to: "old" }, { code: "tray", from: "pose", to: "recent" }]);
    expect([afterAsks(v, BRIEF, true), afterAsks(v, BRIEF, false)]).toEqual([490, 350]);
    expect(judge(answered(set("2045"), ["turn"]), BRIEF)).toMatchObject({ state: "pay", cents: 350, bonus: false });
  });
});
