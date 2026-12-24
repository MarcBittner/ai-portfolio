import { MONTHS, makePlan } from "./plan.js";

const COLUMNS = ["Office", "Program", "Object class", "Measure", ...MONTHS];
const MEASURES = ["plan", "obligated", "committed", "allotment"];
export const MAX_LINES = 5000;

/** @param {string} text @param {string} separator @returns {string[][] | null} null when a quote is left open */
function rows(text, separator) {
  const out = [[""]];
  let quoted = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    const row = /** @type {string[]} */ (out.at(-1));
    if (quoted) {
      if (ch !== '"') row[row.length - 1] += ch;
      else if (text[i + 1] === '"') row[row.length - 1] += text[++i];
      else quoted = false;
    } else if (ch === '"') quoted = true;
    else if (ch === separator) row.push("");
    else if (ch === "\n") out.push([""]);
    else if (ch !== "\r") row[row.length - 1] += ch;
  }
  return quoted ? null : out;
}

/**
 * One row per line and measure. An Allotment row names only the office and gives the amount released each month.
 * @param {string} text @param {number} closed
 * @returns {{plan: import("./plan.js").Plan | null, errors: string[]}}
 */
export function parseCsv(text, closed) {
  const body = text.replace(/^\uFEFF/, "");
  const table = rows(body, body.split("\n", 1)[0].includes("\t") ? "\t" : ",");
  if (!table) return { plan: null, errors: ["A quote is opened and never closed."] };
  const header = table[0].map((h) => h.trim().toLowerCase());
  if (COLUMNS.some((c, i) => header[i] !== c.toLowerCase()))
    return { plan: null, errors: [`The header row must read: ${COLUMNS.join(", ")}.`] };

  /** @type {string[]} */
  const errors = [];
  /** @typedef {{names: [string, string, string], first: number, plan?: number[], obligated?: number[], committed?: number[]}} Row */
  /** @type {Map<string, Row>} */
  const lines = new Map();
  /** @type {Record<string, number[]>} */
  const allotments = Object.create(null);
  table.slice(1).forEach((cells, i) => {
    if (cells.every((c) => !c.trim())) return;
    /** @param {string} why */
    const wrong = (why) => void errors.push(`Row ${i + 2}: ${why}`);
    const [office, program, kind, measureName = ""] = cells.map((c) => c.trim());
    const measure = measureName.toLowerCase();
    if (cells.length < COLUMNS.length) return wrong(`${COLUMNS.length} columns are needed, ${cells.length} found.`);
    if (!MEASURES.includes(measure)) return wrong(`"${measureName}" is not Plan, Obligated, Committed or Allotment.`);
    const names = measure === "allotment" ? [office] : [office, program, kind];
    if (names.some((n) => !n || n.length > 80 || /^[=+@-]/.test(n))) return wrong("a name is missing, too long, or starts with = + - or @.");
    const amounts = cells.slice(4, 16).map((c) => {
      const t = c.trim().replace(/^\$/, "");
      if (t === "") return 0;
      return /^(\d{1,3}(,\d{3})+|\d+)(\.0+)?$/.test(t) ? Number(t.replaceAll(",", "")) : NaN;
    });
    const bad = amounts.findIndex((a) => !(a <= 1e11));
    if (bad >= 0) return wrong(`${MONTHS[bad]} must be a whole amount of zero or more, not "${cells[bad + 4].trim()}".`);
    if (measure === "allotment") {
      if (Object.hasOwn(allotments, office)) return wrong(`${office} already has an allotment.`);
      let running = 0;
      allotments[office] = [0, 3, 6, 9].map((m) => (running += amounts[m] + amounts[m + 1] + amounts[m + 2]));
      return;
    }
    const key = names.join("\u001f");
    /** @type {Row} */
    const line = lines.get(key) ?? { names: /** @type {any} */ (names), first: lines.size };
    const field = /** @type {"plan" | "obligated" | "committed"} */ (measure);
    if (line[field]) return wrong(`${names.join(", ")} already has a ${measure} row.`);
    line[field] = amounts;
    lines.set(key, line);
  });
  const all = [...lines.values()];
  for (const l of all) if (!l.plan) errors.push(`${l.names.join(", ")} has no Plan row.`);
  for (const office of Object.keys(allotments))
    if (!all.some((l) => l.names[0] === office)) errors.push(`${office} has an allotment and no lines.`);
  if (!errors.length && !all.length) errors.push("There are no lines under the header.");
  if (all.length > MAX_LINES) errors.push(`${all.length} lines found. The most is ${MAX_LINES}.`);
  if (errors.length) return { plan: null, errors };

  /** @type {Map<string, number>} */
  const seen = new Map();
  /** @param {string} name */
  const order = (name) => seen.get(name) ?? (seen.set(name, seen.size), seen.size - 1);
  const ranked = all.map((l) => ({ l, o: order(l.names[0]), p: order(l.names.slice(0, 2).join("\u001f")) }));
  ranked.sort((a, b) => a.o - b.o || a.p - b.p || a.l.first - b.l.first);
  const none = Array(12).fill(0);
  /** @param {"plan" | "obligated" | "committed"} measure */
  const pick = (measure) => ranked.map(({ l }) => l[measure] ?? none);
  const plan = makePlan({
    lines: ranked.map(({ l }) => l.names), values: pick("plan"), obligated: pick("obligated"), committed: pick("committed"),
    allotments, closed, epoch: "own", history: [{ revision: 1, analyst: "You", note: "Your lines", cells: 0 }],
  });
  return { plan, errors };
}

/** @param {import("./plan.js").Plan} plan @param {ArrayLike<number>} values */
export function toCsv(plan, values) {
  /** @param {(string | number)[]} cells */
  const row = (cells) => cells.map((c) => (/[",\n]/.test(String(c)) ? `"${String(c).replaceAll('"', '""')}"` : c)).join(",");
  const out = [row(COLUMNS)];
  plan.lines.forEach((names, line) => {
    /** @param {string} measure @param {ArrayLike<number>} from */
    const add = (measure, from) => {
      const amounts = MONTHS.map((_, m) => from[line * 12 + m]);
      if (measure === "Plan" || amounts.some(Boolean)) out.push(row([...names, measure, ...amounts]));
    };
    add("Plan", values);
    add("Obligated", plan.obligated);
    add("Committed", plan.committed);
  });
  for (const [office, limits] of Object.entries(plan.allotments))
    out.push(row([office, "", "", "Allotment", ...MONTHS.map((_, m) => (m % 3 ? 0 : limits[m / 3] - (limits[m / 3 - 1] ?? 0)))]));
  return `${out.join("\n")}\n`;
}
