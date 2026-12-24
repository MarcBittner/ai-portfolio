import { describe, expect, it } from "vitest";
import type { Case, Change, Design, Grade, Report, State, Step, Summary, Version } from "./types";
import { asCaseText, firstToRead, headline, nextStep, nextVersion, parts, readState, rollback, slug } from "./view";

const sum = (resolved: number, fake: number, human: number): Summary => ({
  total: 10, contained: resolved + fake, resolved, good: resolved + human, false_containment: fake, cost: 0,
  grades: { ok_bot: resolved, false_containment: fake, ok_human: human },
});
const report = (o: Partial<Report>): Report => ({
  verdict: "blocked", published: sum(5, 0, 5), draft: sum(5, 3, 2), changes: [], combined: [], cases: [],
  checks: [{ id: "x", label: "", state: "block", detail: "", cases: [] }], ...o,
});
const design = (threshold: number) => ({ intents: [], threshold }) as unknown as Design;
const v = (name: string, d: Design): Version => ({ name, design: d, note: "", at: "", summary: null, release: "" });

describe("decision text", () => {
  it("puts the dashboard number next to what it hides", () => {
    const h = headline(report({}), "v14", "v15");
    expect(h.title).toBe("No publiques v15: 1 regla lo impide");
    expect(h.text).toContain("sube de 50% a 80%");
    expect(h.text).toContain("3 más se van sin solución");
  });
  it("splits a bar into parts that add up to the total", () =>
    expect(parts(sum(5, 3, 2)).reduce((n, p) => n + p.n, 0)).toBe(10));
  it("points at the change that hurts most, then at one that only breaks a rule", () => {
    const c = (key: string, breaks: string[], fixes: string[], advice: string) => ({ key, label: key, breaks, fixes, advice }) as Change;
    const mild = c("mild", ["a"], ["b"], "Revisa: x"), promise = c("promise", [], [], "Corrige o deshaz: x"), worst = c("worst", ["a", "b"], [], "Deshaz: x");
    expect(nextStep(report({ changes: [mild, promise, worst] })).key).toBe("worst");
    expect(nextStep(report({ changes: [mild, promise] })).key).toBe("promise");
    expect(nextStep(report({ changes: [mild] }))).toMatchObject({ key: "" });
  });
  it("opens the critical conversation that got worse", () => {
    const r = (id: string, status: "worse" | "same", grade: Grade) =>
      ({ id, status, published: { grade: "ok_bot" }, draft: { grade } }) as Report["cases"][number];
    const cases = [{ id: "b", critical: true }, { id: "c", critical: true }] as Case[];
    expect(firstToRead(report({ cases: [r("a", "worse", "late"), r("c", "same", "late"), r("b", "worse", "late")] }), cases)).toBe("b");
  });
});

describe("versions", () => {
  const old = design(0.4), bad = design(0.2);
  const s = { published: bad, draft: bad, versions: [v("v14", old), v("v15", bad)], live: "v15" } as unknown as State;
  it("goes back at once and keeps the failed version as the draft", () => {
    const after = rollback(s, s.versions[0], "now");
    expect([after.published, after.draft, after.live]).toEqual([old, bad, "v16"]);
    expect(nextVersion(after.versions)).toBe("v17");
  });
  it("does not overwrite a draft under way", () => {
    const mine = design(0.9);
    expect(rollback({ ...s, draft: mine }, s.versions[0], "now").draft).toBe(mine);
  });
  it("ignores a damaged saved state", () => {
    expect(readState("{")).toBeNull();
    expect(readState('{"draft":{}}')).toBeNull();
  });
});

it("turns a tried chat into a case, with asked data apart from what the customer said", () => {
  const steps = [{ user: "mi caja\npesa menos", kind: "ask_slot", slot: "guia" }, { user: "482913370215", kind: "handoff" }] as Step[];
  expect(asCaseText("Pesaje", steps, "Cobro por sobrepeso", "human", "Facturación", 3, true)).toBe(
    "# Pesaje\nCliente: mi caja pesa menos\nGuía: 482913370215\nEsperado: Cobro por sobrepeso / persona\nCola: Facturación\nLímite: 3\nCrítico: sí");
});

it("makes a free topic key from a Spanish name", () => {
  expect(slug("Envío a otro país", [])).toBe("envio_a_otro_pais");
  expect(slug("Otro", [])).toBe("otro_2");
  expect(slug("123", [])).toBe("tema");
});
