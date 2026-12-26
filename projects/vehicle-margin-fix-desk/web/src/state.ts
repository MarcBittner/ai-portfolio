import runs from "./sample/runs.csv?raw";
import cells from "./sample/cells.csv?raw";
import masses from "./sample/masses.csv?raw";
import fixes from "./sample/fixes.csv?raw";
import tests from "./sample/tests.csv?raw";
import { build, type Tables } from "./engine/parse";
import { FIELDS, RULES } from "./engine/rules";
import type { Rules } from "./engine/model";

export type Saved = { tables: Tables; rules: Rules; picked: string[] };
export const sample = (): Saved => ({ tables: { runs, cells, masses, fixes, tests }, rules: { ...RULES }, picked: [] });
const KEY = "vehicle-margin-fix-desk";

export function load(raw: string | null): Saved {
  try {
    const s = JSON.parse(raw ?? "") as Saved;
    const rules = { ...RULES };
    for (const f of FIELDS.flatMap((g) => g.fields)) {
      const x = s.rules[f.key];
      if (typeof x === "number" && x >= f.min && x <= f.max) rules[f.key] = x;
    }
    if (Object.values(s.tables).every((t) => typeof t === "string") && build(s.tables, rules).vehicle) {
      return { tables: s.tables, rules, picked: Array.isArray(s.picked) ? s.picked.map(String) : [] };
    }
  } catch { /* nothing saved, or saved by an older version */ }
  return sample();
}
export const read = () => { try { return load(localStorage.getItem(KEY)); } catch { return sample(); } };
export const write = (s: Saved) => { try { localStorage.setItem(KEY, JSON.stringify(s)); } catch { /* storage is off: the page still works until it is closed */ } };
