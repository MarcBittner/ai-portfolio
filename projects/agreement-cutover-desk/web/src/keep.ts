import { EMPTY_POD, type Pod, type Result } from "./engine/importer";
import { FILE_NAMES, readFiles, type FileName } from "./engine/parse";
import { DEFAULTS, type Choices } from "./engine/plan";
import { SAMPLE } from "./engine/samples";

export type Desk = {
  files: Record<FileName, string>; own: boolean; choices: Choices;
  /** Keys of the answers that were taken over as proposed, all at once. */
  bulk: string[];
  pod: Pod; results: Result[]; fixed: string[];
};
export const FRESH: Desk = { files: SAMPLE, own: false, choices: DEFAULTS, bulk: [], pod: EMPTY_POD, results: [], fixed: [] };
const KEY = "agreement-cutover-desk:1";

/** A saved desk that no longer reads cleanly is dropped rather than half used. */
export function restore(text: string | null): Desk {
  if (!text) return FRESH;
  try {
    const d = JSON.parse(text) as Desk;
    const c = d.choices;
    const sound = FILE_NAMES.every((f) => typeof d.files[f] === "string") && readFiles(d.files).data
      && /^\d{4}-\d\d-\d\d$/.test(c.cutover) && ["move", "finish"].includes(c.orders) && typeof c.answers === "object" && c.answers
      && [c.signedNow, d.bulk, d.results, d.fixed].every(Array.isArray)
      && [d.pod.agreements, d.pod.orders, d.pod.contracts].every((x) => typeof x === "object" && x);
    return sound ? d : FRESH;
  } catch { return FRESH; }
}

export function load(): Desk {
  try { return restore(localStorage.getItem(KEY)); } catch { return FRESH; }
}
export function save(desk: Desk): boolean {
  try { localStorage.setItem(KEY, JSON.stringify(desk)); return true; } catch { return false; }
}
