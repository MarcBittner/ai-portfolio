import { analyze, buildIndex, evidence, LAST_STEP } from "./engine";
import type { Dataset, Settings } from "./types";

export function clock(ds: Dataset): string {
  let latest = "2000-01-01 00:00";
  for (const list of [ds.inspections, ds.checks]) for (const r of list) if (r.at > latest) latest = r.at;
  return latest;
}

/** The desk has no wall clock: each entry is one minute after the latest record. */
function nextMinute(ds: Dataset): string {
  const t = new Date(`${clock(ds).replace(" ", "T")}:00Z`);
  t.setUTCMinutes(t.getUTCMinutes() + 1);
  return t.toISOString().slice(0, 16).replace("T", " ");
}

export function recordResults(
  ds: Dataset, set: Settings, serials: string[], station: string, result: "accept" | "reject",
): Dataset {
  const ix = buildIndex(ds, set);
  const st = ix.bound.get(station);
  if (!st) throw new Error(`${station} has no detection study for this defect.`);
  if (!st.inService) throw new Error(`${station} failed its last check or has none. Log a passed check before using it.`);
  const at = nextMinute(ds);
  const bySerial = new Map(ds.blades.map((b) => [b.serial, b]));
  const added = serials.map((serial) => {
    const b = bySerial.get(serial);
    if (!b) throw new Error(`There is no blade ${serial}.`);
    if (b.location === "shipped") throw new Error(`${serial} is at the customer, so it cannot be inspected here.`);
    if (ix.defect.has(serial)) throw new Error(`${serial} already has the defect on record.`);
    return { serial, station, at, after: LAST_STEP, result };
  });
  return { ...ds, inspections: [...ds.inspections, ...added] };
}

export function reportDefect(ds: Dataset, serial: string): Dataset {
  const b = ds.blades.find((x) => x.serial === serial);
  if (!b) throw new Error(`There is no blade ${serial}.`);
  if (b.location !== "shipped") throw new Error(`${serial} is in house. Record an inspection result instead.`);
  return { ...ds, blades: ds.blades.map((x) => (x === b ? { ...x, reported: true } : x)) };
}

export function logCheck(ds: Dataset, station: string, result: "pass" | "fail"): Dataset {
  return { ...ds, checks: [...ds.checks, { station, at: nextMinute(ds), result }] };
}

export function release(ds: Dataset, set: Settings, orderId: string): Dataset {
  const order = ds.orders.find((o) => o.id === orderId);
  if (!order) throw new Error(`There is no order ${orderId}.`);
  if (order.released) throw new Error(`${orderId} is already released.`);
  const ix = buildIndex(ds, set);
  const free = analyze(ds, set).blades.filter((b) => b.status === "free" && b.part === order.part);
  if (free.length < order.qty) {
    throw new Error(`${orderId} needs ${order.qty}, and ${free.length} are free. Nothing was released.`);
  }
  const proof = (serial: string) => evidence(ix, serial, LAST_STEP).pod;
  const picked = new Set(
    free.sort((a, b) => proof(b.serial) - proof(a.serial) || a.serial.localeCompare(b.serial))
      .slice(0, order.qty).map((b) => b.serial),
  );
  return {
    ...ds,
    blades: ds.blades.map((b) => (picked.has(b.serial) ? { ...b, location: "shipped", customer: order.customer } : b)),
    orders: ds.orders.map((o) => (o === order ? { ...o, released: true } : o)),
  };
}
