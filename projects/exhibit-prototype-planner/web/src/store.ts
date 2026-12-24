import { partsToSheet, peopleToSheet, readSheets } from "./sheet";
import { CALLS, type Project } from "./types";

const KEY = "exhibit-prototype-planner";

/** A saved project has to pass the same checks as a pasted one. */
export function restore(text: string | null): Project | null {
  try {
    const p = JSON.parse(text ?? "null") as Project | null;
    if (!p) return null;
    const day = (x: unknown) => Number.isInteger(x) && Math.abs(x as number) < 60_000;
    const amount = (x: unknown) => typeof x === "number" && x >= 0 && x <= 1e9;
    const ok =
      typeof p.name === "string" && [p.today, p.opening, ...p.holidays].every(day) && [p.slipPerDay, p.budget].every(amount) &&
      !readSheets(partsToSheet(p.parts), peopleToSheet(p.people)).errors.length &&
      p.parts.every(
        (x) =>
          (x.notBefore === undefined || day(x.notBefore)) &&
          (x.spent === undefined || amount(x.spent)) &&
          (x.lock === undefined || CALLS.includes(x.lock)) &&
          [undefined, "works", "fails"].includes(x.settled),
      );
    return ok ? p : null;
  } catch {
    return null;
  }
}

export function load(): Project | null {
  try {
    return restore(localStorage.getItem(KEY));
  } catch {
    return null;
  }
}

export function save(p: Project) {
  try {
    localStorage.setItem(KEY, JSON.stringify(p));
  } catch {
    // Storage can be full or switched off; the planner works without it.
  }
}
