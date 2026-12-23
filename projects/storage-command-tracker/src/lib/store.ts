import { NextResponse } from "next/server";
import { ApiError, seed, siteTotals } from "./fleet";
import type { Fleet } from "./types";

const holder = globalThis as unknown as { fleet?: Fleet };

export const fleet = () => (holder.fleet ??= seed());
export const reset = () => (holder.fleet = seed());

export function view(f: Fleet) {
  return { now: f.now, units: f.units, commands: f.commands, sites: f.sites.map((s) => ({ ...s, ...siteTotals(f, s.id) })) };
}

export async function handle(fn: () => unknown | Promise<unknown>) {
  try {
    return NextResponse.json(await fn());
  } catch (e) {
    if (e instanceof ApiError) return NextResponse.json({ error: e.message }, { status: e.status });
    if (e instanceof SyntaxError) return NextResponse.json({ error: "Body must be JSON" }, { status: 400 });
    throw e;
  }
}
