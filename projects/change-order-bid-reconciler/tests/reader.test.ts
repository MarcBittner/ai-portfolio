import { describe, expect, it } from "vitest";
import { check, readNote } from "@/lib/reader";
import { LINES, SAMPLES } from "@/lib/seed";

const note = (label: string) => SAMPLES.find((s) => s.label === label)!.note;
const model = (text: string) => async () => ({ text, source: "test model" });

describe("rules reading", () => {
  it("reads quantities and ignores unit numbers", async () => {
    expect(await readNote(note("Drywall overrun"), LINES)).toMatchObject({ ok: true, code: "09-290", quantity: 58 });
    expect(await readNote(note("Added outlets"), LINES)).toMatchObject({ ok: true, code: "26-050", quantity: 14 });
  });
  it("turns a deletion into a credit", async () => {
    expect(await readNote(note("Deleted doors"), LINES)).toMatchObject({ ok: true, code: "08-110", quantity: -3 });
  });
  it("refuses to price a note with no quantity or the wrong unit", async () => {
    expect(await readNote(note("No quantity"), LINES)).toMatchObject({ ok: false });
    const wrong = await readNote(note("Wrong unit"), LINES);
    expect(wrong).toMatchObject({ ok: false });
    expect(!wrong.ok && wrong.reason).toContain("bid in CY");
  });
});

describe("model reading", () => {
  it("uses a supported answer", async () => {
    const d = await readNote(note("Drywall overrun"), LINES, model('{"code":"09-290","quantity":58}'));
    expect(d).toMatchObject({ ok: true, readBy: "test model" });
  });
  it("discards a quantity the note never states", async () => {
    const d = await readNote(note("Drywall overrun"), LINES, model('{"code":"09-290","quantity":580}'));
    expect(d).toMatchObject({ ok: true, quantity: 58 });
    expect(d.readBy).toMatch(/^rules, because the model's reading failed/);
  });
  it("falls back when the model is down", async () => {
    const d = await readNote(note("Added outlets"), LINES, async () => {
      throw new Error("timeout");
    });
    expect(d.readBy).toContain("model unavailable: timeout");
  });
  it("rejects an unknown cost code", () => {
    expect(check("add 5 outlets", { code: "99-999", quantity: 5 }, LINES).ok).toBe(false);
  });
});
