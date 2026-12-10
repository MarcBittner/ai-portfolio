import { customer } from "../lib/data";
import { applyFeedback, assess, buildBox, checkSend } from "../lib/fit";
import { validate } from "../lib/llm";
import { parseWithRules } from "../lib/rules";

const maya = customer("maya")!;
const signals = maya.samples.flatMap((s) => parseWithRules(s));

describe("reading feedback", () => {
  it("reads each sample note into the expected signals", () => {
    expect(signals.map((s) => `${s.area}:${s.direction}`).sort()).toEqual(
      ["inseam:too_long", "length:too_long", "shoulder:too_loose", "sleeve:too_long", "waist:good"],
    );
  });

  it("quotes only words that are in the note", () => {
    for (const s of maya.samples) for (const sig of parseWithRules(s)) expect(s.text).toContain(sig.evidence);
  });
});

describe("model output checks", () => {
  const note = maya.samples[0];

  it("accepts a claim backed by a real quote", () => {
    const r = validate('{"signals":[{"area":"inseam","direction":"too_long","strong":true,"evidence":"way too long"}]}', note);
    expect(r.signals).toHaveLength(1);
  });

  it("rejects invented quotes, impossible pairs and areas the garment lacks", () => {
    const r = validate(
      JSON.stringify({
        signals: [
          { area: "inseam", direction: "too_long", evidence: "ten inches long" },
          { area: "waist", direction: "too_long", evidence: "Waist" },
          { area: "sleeve", direction: "too_long", evidence: "too long" },
        ],
      }),
      note,
    );
    expect(r.signals).toHaveLength(0);
    expect(r.rejected).toHaveLength(3);
  });

  it("reads signals out of a reply with broken outer brackets", () => {
    const r = validate('[{"signals": [{"area":"inseam","direction":"too_long","evidence":"way too long"}], {"signals": [{"area":"waist","direction":"good","evidence":"Waist was perfect"}]}]', note);
    expect(r.signals.map((x) => x.area)).toEqual(["inseam", "waist"]);
  });

  it("rejects a reply that is not JSON", () => {
    expect(validate("Sure! The jeans are long.", note).signals).toHaveLength(0);
  });
});

describe("next box", () => {
  it("moves targets down after 'too long' and changes what ships", () => {
    const { target } = applyFeedback(maya, signals);
    expect(target.inseam).toBeLessThan(maya.target.inseam);
    expect(target.sleeve).toBeLessThan(maya.target.sleeve);
    const after = buildBox(maya, signals);
    expect(after.changes.length).toBeGreaterThan(0);
    for (const p of after.box) expect(maya.lastBox).not.toContain(p.garment.id);
  });

  it("flags a long jean once she has said jeans run long", () => {
    const after = buildBox(maya, signals);
    const flare = after.options.jeans.find((p) => p.garment.id === "jn-04")!;
    expect(assess(flare.garment, maya, after.target).problems[0]).toMatch(/too long/);
  });
});

describe("send gate", () => {
  const box = buildBox(maya, signals).box.map((p) => ({ itemId: p.garment.id, approved: true }));
  const withFlare = box.map((d) => (d.itemId.startsWith("jn") ? { ...d, itemId: "jn-04" } : d));

  it("blocks until every item is approved", () => {
    expect(checkSend(maya, signals, box.map((d) => ({ ...d, approved: false }))).ok).toBe(false);
  });

  it("blocks a poor fit without a reason and records it with one", () => {
    const poor = checkSend(maya, signals, withFlare.map((d) => ({ ...d, overrideReason: d.itemId === "jn-04" ? "" : "stylist checked" })));
    expect(poor.blocks.join(" ")).toMatch(/High Rise Flare/);
    const forced = checkSend(maya, signals, withFlare.map((d) => ({ ...d, overrideReason: "She asked for a flare to hem herself" })));
    expect(forced.ok).toBe(true);
    expect(forced.overrides.length).toBeGreaterThan(0);
  });

  it("refuses a box with a missing category", () => {
    expect(checkSend(maya, signals, box.slice(1)).ok).toBe(false);
  });
});
