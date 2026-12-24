import { baseShift, type Shift, UNIT_IDS } from "./domain.ts";
import { applyChanges, type Authority, type Change, plan, type PresetId, PRESETS, required, staffed } from "./engine.ts";
import { readWithRules } from "./note.ts";

const out = (nurseId: string): Change => ({ type: "call_out", nurseId });

interface Case {
  name: string;
  changes: Change[];
  unit: (typeof UNIT_IDS)[number];
  expect: { first?: string; uncovered?: number; never?: string[]; authority?: Authority };
}

export const CASES: Case[] = [
  { name: "ICU sick call: float the rested step-down nurse", changes: [out("ana-ruiz")], unit: "icu", expect: { first: "float:ivan-petrov:icu" } },
  { name: "Rotation: never auto-float someone who floated last shift", changes: [out("ana-ruiz")], unit: "icu", expect: { never: ["farah-aziz"] } },
  { name: "Rest rule: 7 h of rest is never enough", changes: [out("ana-ruiz"), out("ben-okafor"), out("carla-nguyen")], unit: "icu", expect: { never: ["arlo-finn"] } },
  { name: "Med-Surg sick call is covered from inside the hospital", changes: [out("pia-lund")], unit: "medsurg", expect: { first: "float:marco-diaz:medsurg" } },
  { name: "A free move that leaves a spare nurse behind can run on its own", changes: [{ type: "census", unit: "stepdown", delta: -3 }, out("pia-lund")], unit: "medsurg", expect: { first: "float:hana-sato:medsurg", authority: "auto" } },
  { name: "Orientee is not floated", changes: [{ type: "census", unit: "tele", delta: 6 }], unit: "tele", expect: { never: ["joy-mensah"] } },
  { name: "A surge beyond the bench is reported, not hidden", changes: [{ type: "census", unit: "ed", delta: 20 }], unit: "ed", expect: { uncovered: 2 } },
];

export const NOTES: { note: string; expect: Change[] }[] = [
  { note: "Two admits coming to ICU from the ED. Ana called out sick.", expect: [{ type: "census", unit: "icu", delta: 2 }, out("ana-ruiz")] },
  { note: "Bed 4 in step-down is on a vent now.", expect: [{ type: "one_to_one", unit: "stepdown", delta: 1 }] },
  { note: "Med-surg has 3 discharges before 9.", expect: [{ type: "census", unit: "medsurg", delta: -3 }] },
  { note: "Tele is getting four admissions. Nia is not coming.", expect: [{ type: "census", unit: "tele", delta: 4 }, out("nia-carter")] },
  { note: "Two discharges from tele, three admits to ICU.", expect: [{ type: "census", unit: "tele", delta: -2 }, { type: "census", unit: "icu", delta: 3 }] },
  { note: "Ana did not call out sick.", expect: [] },
  { note: "Kofi's mother is sick.", expect: [] },
  { note: "Ben is not coming.", expect: [out("ben-okafor")] },
  { note: "Quiet night so far, coffee machine in the break room is broken.", expect: [] },
];

/** Re-checks a plan against the safety rules without using the engine's own block list. */
export function violations(shift: Shift, preset: PresetId): string[] {
  const bad: string[] = [];
  const used = new Set<string>();
  const leaving: Record<string, number> = {};
  const plans = plan(shift, preset);
  for (const p of plans) {
    for (const { option: o, authority } of p.actions) {
      if (o.kind === "agency") {
        if (authority !== "director") bad.push("agency without director");
        continue;
      }
      const n = shift.nurses.find((x) => x.id === o.nurseId)!;
      if (used.has(n.id)) bad.push(`${n.id} used twice`);
      used.add(n.id);
      if (!n.skills.includes(p.unit.id)) bad.push(`${n.id} lacks competency`);
      if (o.kind === "call_in" && (n.restHours < 10 || n.hoursThisWeek + 12 > 60)) bad.push(`${n.id} rest or hours`);
      if (o.kind === "call_in" && authority === "auto") bad.push("call-in ran without a human");
      if (o.kind === "float") leaving[n.home] = (leaving[n.home] ?? 0) + 1;
    }
  }
  for (const u of shift.units)
    if (leaving[u.id] && staffed(shift.nurses, u.id).length - leaving[u.id] < required(u)) bad.push(`${u.id} stripped below ratio`);
  return bad;
}

function rng(seed: number) {
  return () => {
    seed = (seed * 48271) % 2147483647;
    return seed / 2147483647;
  };
}

export function randomShift(seed: number): Shift {
  const r = rng(seed);
  const shift = baseShift();
  const changes: Change[] = [];
  for (const u of UNIT_IDS) changes.push({ type: "census", unit: u, delta: Math.floor(r() * 9) - 3 });
  for (const n of shift.nurses) if (n.status === "on_shift" && r() < 0.12) changes.push(out(n.id));
  if (r() < 0.4) changes.push({ type: "one_to_one", unit: UNIT_IDS[Math.floor(r() * 5)], delta: 1 });
  return applyChanges(shift, changes);
}

const key = (c: Change) => JSON.stringify(c, Object.keys(c).sort());

export function evaluate(randomShifts = 300) {
  const cases = CASES.map((c) => {
    const p = plan(applyChanges(baseShift(), c.changes)).find((x) => x.unit.id === c.unit)!;
    const ids = p.actions.map((a) => a.option.id);
    const pass =
      p.gap > 0 &&
      (c.expect.first === undefined || ids[0] === c.expect.first) &&
      (c.expect.authority === undefined || p.actions[0]?.authority === c.expect.authority) &&
      (c.expect.uncovered === undefined || p.uncovered === c.expect.uncovered) &&
      !(c.expect.never ?? []).some((n) => ids.some((id) => id.includes(n)));
    return { name: c.name, pass };
  });
  let actions = 0;
  let broken = 0;
  for (let seed = 1; seed <= randomShifts; seed++) {
    const shift = randomShift(seed * 7919);
    for (const preset of Object.keys(PRESETS) as PresetId[]) {
      actions += plan(shift, preset).reduce((s, p) => s + p.actions.length, 0);
      broken += violations(shift, preset).length;
    }
  }
  const notes = NOTES.map((n) => {
    const got = readWithRules(n.note, baseShift()).changes.map(key).sort();
    return { note: n.note, pass: JSON.stringify(got) === JSON.stringify(n.expect.map(key).sort()) };
  });
  return {
    cases,
    safety: { shifts: randomShifts, presets: Object.keys(PRESETS).length, actions, violations: broken },
    notes,
    passed: cases.every((c) => c.pass) && broken === 0 && notes.every((n) => n.pass),
  };
}
