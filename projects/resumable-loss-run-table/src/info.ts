// What the page needs before anything is built: the pages, the scores and what each score setting would do.
import { library } from "./library.js";
import { LARGE, READERS, SMALL_NEW, SMALL_NOW, points } from "./rules.js";

export const THRESHOLDS = [85, 90, 91, 92, 95, 98, 100];
export const DEFAULT_THRESHOLD = 92;

export function info() {
  const lib = library();
  const kinds = Object.keys(lib.scores[LARGE].kinds);
  const insurer = (kind: string) => lib.packet.find((p) => p.kind === kind)!.insurer;
  const total = (reader: string) => kinds.reduce((n, k) => n + lib.scores[reader].kinds[k].right, 0);
  return {
    thresholds: THRESHOLDS,
    defaultThreshold: DEFAULT_THRESHOLD,
    gateway: !!process.env.LLM_GATEWAY_URL,
    recorded: lib.recorded[LARGE].date,
    pages: lib.packet.map((p, i) => ({ position: i + 1, insurer: p.insurer, scan: p.scan, text: p.text })),
    readers: [LARGE, SMALL_NOW, SMALL_NEW].map((id) => ({
      id, label: READERS[id].label, priceIn: READERS[id].usdPerMillionIn, priceOut: READERS[id].usdPerMillionOut,
      right: total(id), rightValues: lib.scores[id].rightValues, wrongValues: lib.scores[id].wrongValues,
      kinds: kinds.map((k) => ({ insurer: insurer(k), right: lib.scores[id].kinds[k].right, total: lib.scores[id].kinds[k].total, points: points(lib.scores[id].kinds[k]) })),
    })),
    release: lib.release.map((r) => ({ ...r, insurer: insurer(r.kind), evidence: r.evidence && { line: r.evidence.line, what: r.evidence.what } })),
    routes: Object.fromEntries(THRESHOLDS.map((threshold) => {
      const plan = lib.route(threshold);
      const large = kinds.filter((k) => plan[k] === LARGE);
      const best = (k: string) => lib.scores[lib.release.find((r) => r.kind === k)!.allowed ? SMALL_NEW : SMALL_NOW].kinds[k];
      return [threshold, {
        kinds: kinds.map((k) => ({ insurer: insurer(k), reader: READERS[plan[k]].label, large: plan[k] === LARGE })),
        smallPages: lib.packet.filter((p) => plan[p.kind] !== LARGE).length,
        testPagesToLarge: large.reduce((n, k) => n + best(k).total, 0),
        needless: large.reduce((n, k) => n + best(k).right, 0),
      }];
    })),
  };
}
