/**
 * @typedef {[string, string, string]} Line office, program, object class
 * @typedef {"FY" | "Q1" | "Q2" | "Q3" | "Q4" | `M${number}`} Period
 * @typedef {object} Node
 * @property {string[]} path
 * @property {string} label
 * @property {number} from first line
 * @property {number} to one past the last line
 * @property {Node[]} children
 *
 * @typedef {object} Plan
 * @property {Line[]} lines
 * @property {number[]} values one number per line and month
 * @property {number[]} obligated
 * @property {number[]} committed
 * @property {number[]} held obligated and committed together
 * @property {Record<string, number[]>} allotments cumulative by quarter
 * @property {number} closed how many months are closed, counted from October
 * @property {number} fiscalYear
 * @property {string} epoch
 * @property {number} revision
 * @property {{revision: number, analyst: string, note: string, cells: number}[]} history
 * @property {Node} root
 */

export const MONTHS = ["Oct", "Nov", "Dec", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep"];
export const QUARTERS = /** @type {Period[]} */ (["Q1", "Q2", "Q3", "Q4"]);

/**
 * @param {{lines: any[], values: number[][], obligated: number[][], committed: number[][],
 *   allotments: Record<string, number[]>, closed: number, fiscalYear?: number, epoch?: string,
 *   revision?: number, history?: Plan["history"]}} raw
 * @returns {Plan}
 */
export function makePlan(raw) {
  const obligated = raw.obligated.flat();
  const committed = raw.committed.flat();
  return {
    lines: raw.lines,
    values: raw.values.flat(),
    obligated,
    committed,
    held: obligated.map((o, i) => o + committed[i]),
    allotments: raw.allotments,
    closed: raw.closed,
    fiscalYear: raw.fiscalYear ?? 2027,
    epoch: raw.epoch ?? "",
    revision: raw.revision ?? 1,
    history: raw.history ?? [],
    root: tree(raw.lines),
  };
}

/** Lines arrive grouped by office and program. @param {Line[]} lines @returns {Node} */
function tree(lines) {
  /** @type {Node} */
  const root = { path: [], label: "All offices", from: 0, to: lines.length, children: [] };
  lines.forEach((line, index) => {
    let node = root;
    for (const label of line) {
      let child = node.children.at(-1);
      if (child?.label !== label) {
        child = { path: [...node.path, label], label, from: index, to: index, children: [] };
        node.children.push(child);
      }
      child.to = index + 1;
      node = child;
    }
  });
  return root;
}

/** @param {Plan} plan @param {string[]} path */
export function nodeAt(plan, path) {
  /** @type {Node | undefined} */
  let node = plan.root;
  for (const label of path) node = node?.children.find((c) => c.label === label);
  if (!node) throw new Error(`No such row: ${path.join(", ")}`);
  return node;
}

/** @param {string} period @returns {number[]} */
export function monthsOf(period) {
  if (period === "FY") return MONTHS.map((_, m) => m);
  const n = Number(period.slice(1));
  return period[0] === "Q" ? [n * 3 - 3, n * 3 - 2, n * 3 - 1] : [n];
}

/** @param {string} period */
export function periodName(period) {
  return period === "FY" ? "full year" : period[0] === "Q" ? period : MONTHS[Number(period.slice(1))];
}

/** @param {Node} node @param {string} period @returns {number[]} */
export function cellsOf(node, period) {
  const months = monthsOf(period);
  const cells = [];
  for (let line = node.from; line < node.to; line++) for (const m of months) cells.push(line * 12 + m);
  return cells;
}

/** @param {ArrayLike<number>} values @param {Node} node @param {string} period */
export function sum(values, node, period) {
  const months = monthsOf(period);
  let total = 0;
  for (let line = node.from; line < node.to; line++) for (const m of months) total += values[line * 12 + m];
  return total;
}

/** Planned money per office to the end of each quarter. @param {Plan} plan @param {ArrayLike<number>} values */
export function cumulative(plan, values) {
  /** @type {Map<string, number[]>} */
  const out = new Map();
  plan.lines.forEach(([office], line) => {
    let totals = out.get(office);
    if (!totals) out.set(office, (totals = [0, 0, 0, 0]));
    let running = 0;
    for (let m = 0; m < 12; m++) {
      running += values[line * 12 + m];
      if (m % 3 === 2) totals[(m - 2) / 3] += running;
    }
  });
  return out;
}

const whole = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
/** @param {number} n */
export const money = (n) => (n < 0 ? "−$" : "$") + whole.format(Math.abs(n));
/** @param {number} n */
export const count = (n) => whole.format(n);
/** @param {number} n @param {string} one @param {string} [many] */
export const plural = (n, one, many = `${one}s`) => `${count(n)} ${n === 1 ? one : many}`;
