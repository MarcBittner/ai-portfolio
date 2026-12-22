import { SimProviders, VirtualClock, hash, rng } from "../adapters/sim.mjs";
import { type MoveIn, SERVICES, type Service, monthlyCharge, status } from "../domain/enrollment.mjs";
import { type Span, outbox, syncChain } from "./orchestrate.mjs";

export type DesignName = "sync-chain" | "outbox";

export interface Scenario {
  design: DesignName;
  moveIns: number;
  workers: number;
  outage: Service | "none";
  redelivery: boolean;
  seed: number;
}

export const SLO = { acceptP95Ms: 500, readyP95Ms: 120_000, readyShare: 0.99 };

export function parseScenario(input: unknown): Scenario {
  const o = (input ?? {}) as Record<string, unknown>;
  const int = (v: unknown, fallback: number, min: number, max: number) =>
    Number.isFinite(Number(v)) && v !== undefined && v !== "" ? Math.min(max, Math.max(min, Math.trunc(Number(v)))) : fallback;
  return {
    design: o.design === "sync-chain" ? "sync-chain" : "outbox",
    moveIns: int(o.moveIns, 1000, 1, 5000),
    workers: int(o.workers, 64, 1, 512),
    outage: SERVICES.includes(o.outage as Service) ? (o.outage as Service) : "none",
    redelivery: o.redelivery !== false,
    seed: int(o.seed, 7, 0, 1_000_000),
  };
}

export function moveInsFor(count: number, seed: number): MoveIn[] {
  return Array.from({ length: count }, (_, i) => {
    const random = rng(hash(`${seed}|movein|${i}`));
    const services = SERVICES.filter((s) => s === "renters-insurance" || random() < 0.7);
    return { id: `MI-${String(i + 1).padStart(5, "0")}`, unit: `Unit ${100 + Math.floor(random() * 900)}`, services };
  });
}

const p95 = (values: number[]) => {
  if (!values.length) return 0;
  values.sort((a, b) => a - b);
  return values[Math.ceil(values.length * 0.95) - 1]!;
};

export interface Check {
  name: string;
  kind: "functional" | "non-functional";
  pass: boolean;
  observed: string;
}

export function runScenario(s: Scenario) {
  const started = performance.now();
  const clock = new VirtualClock();
  const providers = new SimProviders(
    clock,
    {
      outage: s.outage === "none" ? undefined : { service: s.outage, fromMs: 5_000, toMs: 50_000 },
      errorRate: 0.02,
      lostReplyRate: 0.02,
    },
    s.seed,
  );
  const design = (s.design === "outbox" ? outbox : syncChain)({ clock, providers, workers: s.workers });
  const moveIns = moveInsFor(s.moveIns, s.seed);
  const arrivedMs = new Map<string, number>();
  moveIns.forEach((m, i) => {
    const at = i * 20;
    arrivedMs.set(m.id, at);
    clock.after(at, () => design.submit(m));
    // The property system redelivers one event in twenty; the outbox design must absorb it.
    if (s.redelivery && i % 20 === 0) clock.after(at + 300, () => design.submit(m));
  });
  clock.run();

  const { ledger } = design;
  const all = [...ledger.enrollments.values()];
  const ready = all.filter((e) => status(e) === "ready").length;
  const needsPerson = all.filter((e) => status(e) === "needs-person").length;
  const stranded = all.length - ready - needsPerson;
  const duplicates = [...providers.activations().values()].reduce((n, c) => n + c - 1, 0);
  const since = (m: Map<string, number>) => [...m].map(([id, t]) => t - arrivedMs.get(id)!);
  const acceptP95Ms = p95(since(ledger.acceptedMs));
  const readyP95Ms = p95(since(ledger.finishedMs));
  const activatedUnbilled = [...providers.activations().keys()].filter((key) => {
    const [service, id] = key.split("|") as [Service, string];
    return ledger.enrollments.get(id)!.services[service] !== "active";
  }).length;
  const makespanMs = Math.max(0, ...ledger.finishedMs.values());

  const checks: Check[] = [
    { name: "No service is activated twice", kind: "functional", pass: duplicates === 0, observed: `${duplicates} duplicate activations` },
    { name: "Every move-in ends ready or assigned to a person", kind: "functional", pass: stranded === 0, observed: `${stranded} left half-done` },
    { name: "Billing matches what providers switched on", kind: "functional", pass: activatedUnbilled === 0, observed: `${activatedUnbilled} active but unrecorded` },
    { name: `Resident gets a reply in ${SLO.acceptP95Ms} ms (p95)`, kind: "non-functional", pass: acceptP95Ms <= SLO.acceptP95Ms, observed: `${acceptP95Ms} ms` },
    { name: `Move-in ready in ${SLO.readyP95Ms / 1000} s (p95)`, kind: "non-functional", pass: readyP95Ms <= SLO.readyP95Ms, observed: `${(readyP95Ms / 1000).toFixed(1)} s` },
    { name: `${SLO.readyShare * 100}% fully ready without a person`, kind: "non-functional", pass: ready / all.length >= SLO.readyShare, observed: `${((100 * ready) / all.length).toFixed(1)}%` },
  ];

  const byMoveIn = new Map<string, Span[]>();
  for (const span of ledger.spans) {
    const list = byMoveIn.get(span.moveIn);
    if (list) list.push(span);
    else byMoveIn.set(span.moveIn, [span]);
  }
  let worst: Span[] = [];
  let worstId = all[0]!.id;
  for (const [id, spans] of byMoveIn) {
    if (spans.length > worst.length) [worst, worstId] = [spans, id];
  }
  const traced = ledger.enrollments.get(worstId)!;

  return {
    scenario: s,
    checks,
    totals: {
      moveIns: all.length,
      ready,
      needsPerson,
      stranded,
      providerCalls: ledger.spans.length,
      acceptP95Ms,
      readyP95Ms,
      makespanMs,
      perSecond: makespanMs ? Number((ready / (makespanMs / 1000)).toFixed(1)) : 0,
      monthlyBilledCents: all.reduce((sum, e) => sum + monthlyCharge(e), 0),
      engineMs: Math.round(performance.now() - started),
    },
    trace: { moveIn: worstId, unit: traced.unit, status: status(traced), services: traced.services, spans: worst },
  };
}

export function scaling(s: Scenario) {
  return [8, 16, 32, 64, 128, 256].map((workers) => {
    const { totals } = runScenario({ ...s, workers });
    return { workers, acceptP95Ms: totals.acceptP95Ms, readyP95Ms: totals.readyP95Ms, perSecond: totals.perSecond };
  });
}
