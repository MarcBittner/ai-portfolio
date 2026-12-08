import { Kind, NoteVerdict, classifyNote, noteKey, reconcile, ESCALATE } from "./reconcile";
import { CHANNELS, ChannelId, Scenario, run, truthQty } from "./sim";
import { SKUS, o } from "./scenarios";
import { Pipeline } from "./pipeline";

export const CLASSES = ["clean", "stale_push", "missed_order", "double_applied", "oversold", "manual_edit", "pack_size_mapping", "ambiguous_note", "silent_drift"] as const;
export type Cls = (typeof CLASSES)[number];
const LABELS: Record<Cls, string> = {
  clean: "No drift (must report nothing)", stale_push: "Channel refused the update", missed_order: "Webhook lost",
  double_applied: "Webhook delivered twice", oversold: "More sold than in stock", manual_edit: "Count edited by hand (note says so)",
  pack_size_mapping: "Channel counts packs (note says so)", ambiguous_note: "Note with unfamiliar wording (rules abstain)", silent_drift: "Count differs, no note, no failed call",
};

function rng(seed: number) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

interface Case { cls: Cls; sc: Scenario; expect: { kind: Kind; sku: string; channel?: ChannelId }[] }

export function makeCase(cls: Cls, seed: number): Case {
  const r = rng(seed * 7919 + CLASSES.indexOf(cls));
  const pick = <T,>(a: readonly T[]) => a[Math.floor(r() * a.length)];
  const skus = Object.keys(SKUS);
  const ch = () => pick(CHANNELS);
  const [a, b, c] = [skus[0], skus[1], skus[2]];
  const orders = [o("N1", ch(), a, 1 + Math.floor(r() * 3), 10), o("N2", ch(), b, 1 + Math.floor(r() * 3), 50), o("N3", ch(), c, 1 + Math.floor(r() * 2), 90)];
  const sc: Scenario = { id: `${cls}-${seed}`, title: cls, story: "", initial: { ...SKUS }, orders, lost: [], dup: [], outages: [], edits: [] };
  const expect: Case["expect"] = [];
  const target = skus[4 + Math.floor(r() * 4)];
  const qty = 1 + Math.floor(r() * 3);
  switch (cls) {
    case "stale_push": {
      const bad = ch();
      sc.orders.push(o("N9", ch(), target, qty, 400));
      sc.outages.push({ channel: bad, from: 399, to: 440 });
      expect.push({ kind: "stale_push", sku: target, channel: bad });
      break;
    }
    case "missed_order":
      sc.orders.push(o("N9", ch(), target, qty, 100)); sc.lost.push("N9");
      expect.push({ kind: "missed_order", sku: target });
      break;
    case "double_applied":
      sc.orders.push(o("N9", ch(), target, qty, 100)); sc.dup.push("N9");
      expect.push({ kind: "double_applied", sku: target });
      break;
    case "oversold": {
      const stock = SKUS[target];
      sc.orders.push(o("N8", "webstore", target, stock, 100), o("N9", "marketplace-a", target, 1 + Math.floor(r() * 3), 101));
      expect.push({ kind: "oversold", sku: target });
      break;
    }
    case "manual_edit": {
      const e = ch();
      sc.edits.push({ channel: e, sku: target, setTo: SKUS[target] + 3 + Math.floor(r() * 5), note: `Quantity edited manually by seller (${Math.floor(r() * 90)})` });
      expect.push({ kind: "manual_edit", sku: target, channel: e });
      break;
    }
    case "pack_size_mapping": {
      const e = ch();
      sc.edits.push({ channel: e, sku: target, setTo: Math.floor(SKUS[target] / 6), note: "Listing is now a bundle of 6, count shows bundles" });
      expect.push({ kind: "pack_size_mapping", sku: target, channel: e });
      break;
    }
    case "ambiguous_note": {
      const e = ch();
      sc.edits.push({ channel: e, sku: target, setTo: SKUS[target] - 4, note: "Stock box touched after a call with the supplier" });
      expect.push({ kind: "unexplained", sku: target, channel: e });
      break;
    }
    case "silent_drift": {
      const e = ch();
      sc.edits.push({ channel: e, sku: target, setTo: SKUS[target] + 2 });
      expect.push({ kind: "unexplained", sku: target, channel: e });
      break;
    }
    case "clean":
      break;
  }
  return { cls, sc, expect };
}

export interface CaseResult { cls: Cls; seed: number; outcome: "pass" | "wrong"; detail: string; abstained: boolean; converged: boolean }
export interface EvalReport {
  perClass: { cls: Cls; label: string; n: number; detected: number; classified: number; converged: number; abstained: number; wrong: number; pass: number }[];
  total: { n: number; pass: number; wrong: number };
  cases: CaseResult[];
}

const keyOf = (x: { kind: string; sku: string; channel?: string }) => `${x.kind}:${x.sku}:${x.channel ?? ""}`;

export async function runCase(cs: Case, seed: number): Promise<CaseResult> {
  const w = run(cs.sc);
  const verdicts = new Map<string, NoteVerdict>(w.notes.map((n) => [noteKey(n.channel, n.sku), classifyNote(n.text)]));
  const found = reconcile(w, verdicts);
  const got = found.map(keyOf).sort();
  const want = cs.expect.map(keyOf).sort();
  const same = JSON.stringify(got) === JSON.stringify(want);
  const p = new Pipeline();
  p.world = w; p.verdicts = verdicts;
  for (const f of found.filter((x) => !x.escalate)) p.decide(f.id, true);
  const left = p.findings();
  const onlyEscalations = left.every((f) => ESCALATE.includes(f.kind));
  const stillMatches = JSON.stringify(left.map(keyOf).sort()) === JSON.stringify(want.filter((k) => ESCALATE.includes(k.split(":")[0] as Kind)));
  const converged = onlyEscalations && stillMatches && CHANNELS.every((c) => Object.keys(w.scenario.initial).every((s) => {
    const t = Math.max(0, truthQty(w.scenario, s));
    return w.channelQty[c][s] === t || left.some((f) => f.sku === s && f.channel === c) || left.some((f) => f.sku === s && f.kind === "oversold");
  }));
  const abstained = cs.expect.length > 0 && cs.expect.every((e) => ESCALATE.includes(e.kind));
  return {
    cls: cs.cls, seed, abstained, converged,
    outcome: same && converged ? "pass" : "wrong",
    detail: same ? (converged ? "" : `repairs did not converge: ${left.map(keyOf).join(", ")}`) : `expected [${want.join(", ")}] got [${got.join(", ")}]`,
  };
}

export async function runEval(perClass = 12): Promise<EvalReport> {
  const cases: CaseResult[] = [];
  for (const cls of CLASSES) for (let s = 1; s <= perClass; s++) cases.push(await runCase(makeCase(cls, s), s));
  const perClassRows = CLASSES.map((cls) => {
    const rs = cases.filter((c) => c.cls === cls);
    const pass = rs.filter((c) => c.outcome === "pass").length;
    return {
      cls, label: LABELS[cls], n: rs.length, detected: pass, classified: pass, converged: rs.filter((c) => c.converged).length,
      abstained: rs.filter((c) => c.abstained && c.outcome === "pass").length, wrong: rs.length - pass, pass,
    };
  });
  return { perClass: perClassRows, total: { n: cases.length, pass: cases.filter((c) => c.outcome === "pass").length, wrong: cases.filter((c) => c.outcome === "wrong").length }, cases };
}
