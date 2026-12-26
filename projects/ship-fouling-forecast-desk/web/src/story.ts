import type { Answer, Dose, Judged, Plan } from "./types";
import { DOSES } from "./types";

export const usd = (x: number) => "$" + Math.round(x).toLocaleString("en-US");
export const dayCount = (x: number) => `${short(x)} days`;

const short = (x: number) => (x < 10 ? x.toFixed(1) : String(Math.round(x)));
export const span = (from: number, to: number) => `${short(from)} to ${short(to)}`;
export const daysAtRest = (n: number) => `${n} ${n === 1 ? "day" : "days"}`;

export function headline(plans: Pick<Plan, "timer" | "cost">[]): string {
  const saved = plans.reduce((n, p) => n + p.timer - p.cost, 0);
  const who = plans.length === 1 ? "This plan costs" : `These ${plans.length} plans cost`;
  return saved < 1 ? `${who} the same as one dose in every port` : `${who} ${usd(saved)} less than the same dose in every port`;
}

export interface Change { ship: string; port: string; stay: number; from: Dose; to: Dose }

/** Doses that differ between two answers, for ships whose voyage is still the same. */
export function changes(before: Answer | null, after: Answer): Change[] {
  return after.plans.flatMap((p) => {
    const old = before?.plans.find((x) => x.ship === p.ship);
    if (!old || route(old) !== route(p)) return [];
    return p.stays.flatMap((s, i) => (s.dose === old.stays[i].dose ? [] : [{ ship: p.ship, port: s.port, stay: i, from: old.stays[i].dose, to: s.dose }]));
  });
}

const route = (p: Plan) => p.stays.map((s) => `${s.port}/${s.days}`).join();

export function doseNews(list: Change[]): string[] {
  const ships = [...new Set(list.map((c) => c.ship))];
  return ships.map((ship) => {
    const own = list.filter((c) => c.ship === ship).sort((a, b) => rise(b) - rise(a));
    return `${ship}: ${own.map((c) => `${c.port} from ${c.from} to ${c.to}`).join(", ")}.`;
  });
}
const rise = (c: Change) => DOSES.indexOf(c.to) - DOSES.indexOf(c.from);

export interface News { tone: "used" | "held" | "settled"; title: string; lines: string[] }

/** What the newest reading did. */
export function news(before: Answer | null, after: Answer, r: Judged): News {
  const seen = `${r.ship}${r.source === "diver" ? "'s diver" : ""} found ${r.slime}% slime at ${r.port} after ${daysAtRest(r.days)}. The forecast was ${r.low.toFixed(0)} to ${r.high.toFixed(0)}%.`;
  const moved = doseNews(changes(before, after));
  if (r.state === "held") {
    const lines = [seen, "No forecast and no dose changed. A coated or broken sensor looks just like this."];
    const b = after.believed;
    if (b && b.id === r.id) {
      const plan = after.plans.find((p) => p.ship === b.ship)!;
      lines.push(`Had we believed it, ${b.ship} would run ${plan.stays.map((s, i) => `${s.port} ${b.doses[i]}`).join(", ")}. If today's forecast is right, that costs ${usd(b.loss)} more.`);
    }
    return { tone: "held", title: `Held back: ${r.ship}'s reading at ${r.port} does not fit`, lines };
  }
  const was = before?.ports.find((p) => p.name === r.port);
  const now = after.ports.find((p) => p.name === r.port);
  const clock = was && now ? `Barnacles can settle at ${r.port} after about ${dayCount(now.days)} at rest. Before this reading it was ${dayCount(was.days)}.` : "";
  const dropped = after.readings.filter((x) => x.state === "dropped" && x.ship === r.ship).length;
  if (r.source === "diver" && dropped) {
    return {
      tone: "settled", title: `The diver settled it: ${r.ship}'s sensor is wrong`,
      lines: [seen, `${dropped === 1 ? `1 sensor reading from ${r.ship} no longer counts.` : `${dropped} sensor readings from ${r.ship} no longer count, the earlier ones included.`} The diver's number does.`, clock, ...(moved.length ? ["Doses that changed. " + moved.join(" ")] : ["No dose had to change."])].filter(Boolean),
    };
  }
  return {
    tone: "used", title: moved.length ? `One ship's reading changed ${new Set(changes(before, after).map((c) => c.ship)).size === 1 ? "another plan" : "the plans"}` : "The forecast learned, and the plans stand",
    lines: [seen, clock, ...(moved.length ? ["Doses that changed. " + moved.join(" ")] : ["No dose had to change."])].filter(Boolean),
  };
}
