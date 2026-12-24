import { afterEach, describe, expect, test } from "bun:test";
import { baseShift } from "../src/domain.ts";
import { applyChanges, plan, PRESETS, type PresetId, type ShiftEvent } from "../src/engine.ts";
import { randomShift } from "../src/evals.ts";
import * as engine from "../src/engine.ts";
import * as reader from "../src/note.ts";
import { handle } from "../src/server.ts";

const post = async (path: string, payload: unknown, headers = {}) => {
  const r = await handle(new Request(`http://x${path}`, { method: "POST", headers, body: JSON.stringify(payload) }));
  return { status: r.status, body: (await r.json()) as any };
};
const planned = (changes: unknown[], preset = "balanced") => post("/api/plan", { changes, preset });
const unit = (view: any, id: string) => view.units.find((u: any) => u.unit.id === id);

const sick = { type: "call_out", nurseId: "ana-ruiz" };
const ivan = { type: "decision", unit: "icu", optionId: "float:ivan-petrov:icu", preset: "balanced", reason: "" };
const farah = { ...ivan, optionId: "float:farah-aziz:icu", reason: "She asked for this unit tonight" };

describe("an accepted decision changes the shift", () => {
  test("a float fills the gap and leaves the sending unit one nurse lighter", async () => {
    const before = (await planned([sick])).body;
    expect([unit(before, "icu").have, unit(before, "stepdown").have]).toEqual([4, 4]);
    const after = (await planned([sick, ivan])).body;
    expect([unit(after, "icu").have, unit(after, "icu").need]).toEqual([5, 5]);
    expect(unit(after, "stepdown").have).toBe(3);
    expect(after.units.map((u: any) => u.gap)).toEqual([0, 0, 0, 0, 0]);
    expect(unit(after, "icu").options).toEqual([]);
  });

  test("an override fills the gap too", async () => {
    const after = (await planned([sick, farah])).body;
    expect(unit(after, "icu").have).toBe(5);
    expect(unit(after, "stepdown").have).toBe(3);
  });

  test("a called-in nurse and an agency nurse are added", async () => {
    for (const optionId of ["call_in:yusuf-kaya:icu", "agency:0:icu"]) {
      const { body } = await planned([sick, { ...ivan, optionId, reason: "Keep step-down as it is" }]);
      expect(unit(body, "icu").gap).toBe(0);
      expect(unit(body, "stepdown").have).toBe(4);
    }
  });

  test("the same gap cannot be filled twice", async () => {
    const { optionId, reason } = farah;
    const { body } = await post("/api/decide", { changes: [sick, ivan], preset: "balanced", unit: "icu", optionId, reason });
    expect(body.ok).toBe(false);
    expect(body.reason).toContain("already filled");
  });

  test("a nurse who already moved is not offered again", async () => {
    const { body } = await planned([sick, ivan, { type: "census", unit: "icu", delta: 4 }]);
    expect(unit(body, "icu").gap).toBe(2);
    expect(unit(body, "icu").options.some((o: any) => o.nurseId === "ivan-petrov")).toBe(false);
  });

  test("a history with a refused decision is a 409, not a silent skip", async () => {
    expect((await planned([sick, ivan, farah])).status).toBe(409);
    expect((await planned([sick, { ...ivan, optionId: "call_in:arlo-finn:icu", reason: "he says he is fine" }])).status).toBe(409);
  });

  test("approving every recommendation closes what the plan said it would, and strips no unit", () => {
    for (let seed = 1; seed <= 60; seed++)
      for (const preset of Object.keys(PRESETS) as PresetId[]) {
        let shift = randomShift(seed * 31);
        const promised = plan(shift, preset).map((u) => u.uncovered);
        for (let i = 0; i < 60; i++) {
          const u = plan(shift, preset).find((x) => x.actions.length);
          if (!u) break;
          const event: ShiftEvent = { type: "decision", unit: u.unit.id, optionId: u.actions[0].option.id, preset, reason: "" };
          shift = engine.replay(shift, [event]).shift;
        }
        expect(plan(shift, preset).map((u) => u.gap)).toEqual(promised);
      }
  });
});

describe("decision log", () => {
  test("a second note and a new priority keep it", async () => {
    const { body } = await planned([sick, farah, { type: "call_out", nurseId: "pia-lund" }], "cost");
    expect(body.log).toHaveLength(1);
    expect(body.log[0]).toMatchObject({ unit: "icu", followedEngine: false, reason: farah.reason, earlier: false });
    expect(body.log[0].option.who).toBe("Farah Aziz");
  });

  test("starting another sample restores the shift and marks the old entries", async () => {
    const { body } = await planned([sick, ivan, { type: "new_shift" }]);
    expect(unit(body, "stepdown").have).toBe(4);
    expect(body.log.map((e: any) => e.earlier)).toEqual([true]);
  });
});

describe("where automation ends", () => {
  test("one sample leads to a move the engine can run", () => {
    const found = reader.SAMPLES.flatMap((s) =>
      plan(applyChanges(baseShift(), reader.readWithRules(s.note, baseShift()).changes)).flatMap((u) => u.actions));
    expect(found.filter((a) => a.authority === "auto").map((a) => a.option.id)).toEqual(["float:hana-sato:medsurg"]);
  });
});

describe("a denial is not a sick call", () => {
  const out = (note: string) =>
    reader.readWithRules(note, baseShift()).changes.map((c) => (c.type === "call_out" ? c.nurseId : c.type));

  test.each([
    ["Ana did not call out sick", []],
    ["Ana isn't sick", []],
    ["Ana isn’t sick", []],
    ["Kofi's mother is sick", []],
    ["Ana and Ben are not sick", []],
    ["Ben is not coming", ["ben-okafor"]],
    ["Ben isn't coming", ["ben-okafor"]],
    ["Kofi's not coming", ["kofi-boateng"]],
    ["Kofi's sick", ["kofi-boateng"]],
    ["Ana is not sick, but Ben called out", ["ben-okafor"]],
    ["Ana is not sick\nBen called out", ["ben-okafor"]],
    ["Ben is not coming because he is sick", ["ben-okafor"]],
    ["Ana, who floated last night, called out", ["ana-ruiz"]],
  ] as [string, string[]][])("%s", (note, expected) => {
    expect(out(note)).toEqual(expected);
  });

  test("a model line that contradicts the note is dropped", () => {
    for (const [line, note] of [["SICK | Ana", "Ana did not call out sick"], ["SICK | Kofi", "Kofi's mother is sick"]]) {
      const r = reader.checkModelAnswer(line, note, baseShift());
      expect(r.changes).toEqual([]);
      expect(r.rejected).toHaveLength(1);
    }
    expect(reader.checkModelAnswer("SICK | Ben", "Ben is not coming", baseShift()).changes).toHaveLength(1);
  });
});

describe("model wording", () => {
  const realFetch = globalThis.fetch;
  afterEach(() => {
    globalThis.fetch = realFetch;
    delete process.env.LLM_GATEWAY_URL;
  });
  const read = async (label: string, status = 200) => {
    process.env.LLM_GATEWAY_URL = "http://gateway";
    globalThis.fetch = (async () =>
      Response.json({ choices: [{ message: { content: "SICK | Ana" } }], x_tier: "fallback", x_label: label }, { status })) as any;
    return post("/api/note", { note: "Ana called out", changes: [], useModel: true });
  };

  test("names the model and does not pass on the gateway's label", async () => {
    const small = await read("small fallback model (CPU, qwen2.5-3b-instruct) - shorter and less capable than the free hosted models");
    expect(small.body.message).toBe("Read by a small language model (Qwen 2.5 3B), then checked by code.");
    const other = await read("fallback, less capable");
    expect(other.body.message).toBe("Read by a language model, then checked by code.");
  });

  test("a failing gateway falls back to the rules", async () => {
    const { status, body } = await read("", 503);
    expect([status, body.source, body.changes.length]).toEqual([200, "rules", 1]);
  });
});

test("the runner-up line says which way the penalty counts", () => {
  const icu = plan(applyChanges(baseShift(), [{ type: "call_out", nurseId: "ana-ruiz" }]))[0];
  expect(icu.actions[0].insteadOf).toContain("lower is better");
});
