import { makePlan } from "./planner";
import type { Way } from "./types";

export interface Change {
  wayId: string;
  text: string;
  /** Hands-on minutes IT no longer spends on a leaver like this one. */
  minutesSaved: number;
  /** Change in members x hours after leaving. Positive means more exposure. */
  recordHours: number;
}

const SSO = { signIn: "sso", removal: "removes", removalMinutes: 40 } as const;

function option(w: Way): { text: string; becomes: Way | null } | null {
  if (w.kind === "app" && w.signIn === "password") {
    return { text: `${w.name}: turn off passwords, use single sign-on with automatic removal`, becomes: { ...w, ...SSO } };
  }
  if (w.kind === "app" && w.signIn === "sso" && w.removal !== "removes" && w.handsOn !== null) {
    return { text: `${w.name}: let the identity system remove users, not only create them`, becomes: { ...w, ...SSO } };
  }
  if (w.kind === "shared") {
    return {
      text: `${w.name}: replace the shared password with named accounts behind single sign-on`,
      becomes: { ...w, ...SSO, kind: "app", sessionMinutes: 480, closesWith: null },
    };
  }
  if (w.kind === "token") return { text: `${w.name}: move it from the person to a service account for good`, becomes: null };
  if (w.kind === "forward") return { text: `${w.name}: block forwarding to outside addresses for everyone`, becomes: null };
  return null;
}

export function changesWorthMaking(ways: Way[], target: number, notice: number): Change[] {
  if (!ways.some((w) => w.kind === "identity")) return [];
  const before = makePlan(ways, target, notice);
  return ways.flatMap((w): Change[] => {
    const o = option(w);
    if (!o) return [];
    const after = makePlan(ways.flatMap((x) => (x !== w ? [x] : o.becomes ? [o.becomes] : [])), target, notice);
    const minutesSaved = before.handsOnMinutes - after.handsOnMinutes;
    return minutesSaved > 0 ? [{ wayId: w.id, text: o.text, minutesSaved, recordHours: after.recordHours - before.recordHours }] : [];
  }).sort((a, b) => b.minutesSaved - a.minutesSaved || a.recordHours - b.recordHours);
}
