export type Status = "Available" | "Charging" | "SuspendedEV" | "SuspendedEVSE" | "Faulted";

export interface Session {
  vehicle: string;
  batteryKwh: number;
  soc: number;
  targetSoc: number;
  requiredSoc: number;
  departureMin: number;
  priority: boolean;
}

export interface Charger {
  id: string;
  site: string;
  maxKw: number;
  status: Status;
  powerKw: number;
  heartbeatMin: number;
  lastPowerMin: number;
  plugInMin: number;
  commsLost: boolean;
  errorCode: string;
  session: Session | null;
  ack: string | null;
}

export interface Site {
  id: string;
  name: string;
  region: "US" | "EU";
  capKw: number;
}

export const SITES: Site[] = [
  { id: "BAY", name: "Bayside Freight Depot", region: "US", capKw: 4000 },
  { id: "RIV", name: "Riverside Transit Yard", region: "US", capKw: 3600 },
  { id: "NOR", name: "Nordhamn Logistics Hub", region: "EU", capKw: 1800 },
];

export const STEP_MIN = 5;
export const END_MIN = 720;

interface Incident {
  at: number;
  charger: string;
  apply: (c: Charger) => void;
}

const INCIDENTS: Incident[] = [
  { at: 10, charger: "BAY-07", apply: (c) => { c.status = "SuspendedEVSE"; c.powerKw = 0; c.errorCode = "NoError"; } },
  { at: 15, charger: "RIV-12", apply: (c) => { c.status = "Faulted"; c.powerKw = 0; c.errorCode = "GroundFailure"; } },
  { at: 20, charger: "RIV-05", apply: (c) => { c.commsLost = true; } },
];

function rng(seed: number) {
  let a = seed;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const pad = (n: number) => String(n).padStart(2, "0");

export function seedChargers(): Charger[] {
  const r = rng(42);
  const out: Charger[] = [];
  let truck = 200;
  for (const s of SITES)
    for (let i = 1; i <= 40; i++) {
      const id = `${s.id}-${pad(i)}`;
      const occupied = r() < 0.7;
      const soc = Math.round(35 + r() * 40);
      out.push({
        id, site: s.id, maxKw: i % 4 === 0 ? 350 : 150, status: occupied ? "Charging" : "Available",
        powerKw: 0, heartbeatMin: 0, lastPowerMin: 0, plugInMin: -60, commsLost: false, errorCode: "NoError", ack: null,
        session: occupied
          ? { vehicle: `TRK-${truck++}`, batteryKwh: 500, soc, targetSoc: 90, requiredSoc: 30, departureMin: 540 + Math.round(r() * 180), priority: false }
          : null,
      });
    }
  const set = (id: string, patch: Partial<Charger>, session: Partial<Session> | null) => {
    const c = out.find((x) => x.id === id)!;
    Object.assign(c, patch);
    c.session = session === null ? null : { vehicle: "TRK-100", batteryKwh: 500, soc: 50, targetSoc: 90, requiredSoc: 30, departureMin: 600, priority: false, ...c.session, ...session };
  };
  set("BAY-07", { status: "Charging" }, { vehicle: "TRK-118", soc: 38, requiredSoc: 70, departureMin: 420 });
  set("RIV-12", { status: "Charging" }, { vehicle: "TRK-131", soc: 44, requiredSoc: 75, departureMin: 360 });
  set("RIV-05", { status: "Charging" }, { vehicle: "TRK-127", soc: 52 });
  set("RIV-31", { status: "Available" }, null);
  set("RIV-33", { status: "Available" }, null);
  set("NOR-03", { status: "SuspendedEV" }, { vehicle: "TRK-142", soc: 92 });
  set("NOR-18", { status: "Charging" }, { vehicle: "TRK-155", batteryKwh: 540, soc: 40, requiredSoc: 85, departureMin: 240 });
  return out;
}

function wantKw(c: Charger): number {
  if (c.commsLost || c.status !== "Charging" || !c.session || c.session.soc >= c.session.targetSoc) return 0;
  return c.session.soc >= 80 ? c.maxKw / 2 : c.maxKw;
}

export function allocate(site: Site, chargers: Charger[]): Map<string, number> {
  const out = new Map<string, number>();
  let left = site.capKw;
  const live = chargers.filter((c) => c.site === site.id && wantKw(c) > 0);
  for (const c of live.filter((c) => c.session!.priority)) {
    const kw = Math.min(wantKw(c), left);
    out.set(c.id, kw);
    left -= kw;
  }
  const rest = live.filter((c) => !c.session!.priority);
  const demand = rest.reduce((a, c) => a + wantKw(c), 0);
  const scale = demand > left ? left / demand : 1;
  for (const c of rest) out.set(c.id, Math.round(wantKw(c) * scale * 10) / 10);
  return out;
}

export function step(chargers: Charger[], fromMin: number): number {
  const t = fromMin + STEP_MIN;
  for (const inc of INCIDENTS) if (inc.at > fromMin && inc.at <= t) inc.apply(chargers.find((c) => c.id === inc.charger)!);
  for (const site of SITES) {
    const alloc = allocate(site, chargers);
    for (const c of chargers.filter((x) => x.site === site.id)) {
      if (c.commsLost) continue;
      c.heartbeatMin = t;
      if (c.status === "Charging" && c.session) {
        const kw = alloc.get(c.id) ?? 0;
        c.powerKw = kw;
        c.session.soc = Math.min(100, Math.round((c.session.soc + (kw * STEP_MIN) / 60 / c.session.batteryKwh * 100) * 10) / 10);
        if (c.session.soc >= c.session.targetSoc) {
          c.status = "SuspendedEV";
          c.powerKw = 0;
        }
      } else if (c.status !== "Charging") c.powerKw = 0;
      if (c.powerKw >= 1 || !c.session) c.lastPowerMin = t;
    }
  }
  return t;
}

export function siteDrawKw(site: Site, chargers: Charger[]): number {
  return Math.round(chargers.filter((c) => c.site === site.id).reduce((a, c) => a + (c.commsLost ? 0 : c.powerKw), 0));
}
