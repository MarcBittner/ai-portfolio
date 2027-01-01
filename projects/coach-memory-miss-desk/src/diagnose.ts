import type { Fate, Fault, Finding, Label, Placed, Policy, Row, Step } from "./types.ts";

export const SCORE_FLOOR = 0.1;
type Forced = Record<Step, Set<string>>;
const none = (): Forced => ({ write: new Set(), update: new Set(), find: new Set(), fit: new Set() });

/** Ranks the open notes of one case and fills the room. `forced` repairs one step by hand for the lines it names. */
export function place(rows: Row[], policy: Policy, forced: Forced = none()): Placed[] {
  const placed = new Map<string, Placed>();
  const put = (r: Row, fate: Fate, rank: number | null = null) => placed.set(r.lineId, { ...r, fate, rank });
  const open: Row[] = [];
  for (const r of rows) {
    if (!r.kept && !forced.write.has(r.lineId)) put(r, r.kind ? "unwritten" : "nothing");
    else if (r.closedBy && !forced.update.has(r.lineId)) put(r, "closed");
    else if (r.limitedBy && !forced.update.has(r.lineId)) put(r, "limited");
    else if (r.kind === "limit") put(r, "unranked");
    else open.push(r);
  }
  const first = (r: Row) => policy.healthFirst && r.kind === "health";
  open.sort((a, b) => Number(first(b)) - Number(first(a)) || b.score - a.score || (b.saidOn < a.saidOn ? -1 : b.saidOn > a.saidOn ? 1 : b.seq - a.seq));
  const ranked = open.filter((r) => !forced.find.has(r.lineId));
  const pulled = open.filter((r) => forced.find.has(r.lineId));
  ranked.splice(Math.max(0, policy.notes - pulled.length), 0, ...pulled);

  const picked: { row: Row; rank: number }[] = [];
  ranked.forEach((row, i) => {
    const good = first(row) || row.score >= SCORE_FLOOR || forced.find.has(row.lineId);
    if (good && i < policy.notes) picked.push({ row, rank: i + 1 });
    else put(row, "unranked", i + 1);
  });
  let room = policy.room;
  const order = [...picked.filter((p) => forced.fit.has(p.row.lineId)), ...picked.filter((p) => !forced.fit.has(p.row.lineId))];
  for (const { row, rank } of order) {
    const fits = row.tokens <= room || forced.fit.has(row.lineId);
    if (fits) room -= row.tokens;
    put(row, fits ? "in" : "cut", rank);
  }
  return rows.map((r) => placed.get(r.lineId)!);
}

const STEP_OF: Record<Exclude<Fate, "in">, Step> = {
  nothing: "write", unwritten: "write", closed: "update", limited: "update", unranked: "find", cut: "fit",
};

const ORDER: Step[] = ["write", "update", "find", "fit"];
/** All faults of a case in the order of the steps. An early fault often causes a later one. */
export const faultsInOrder = (findings: Finding[]): Fault[] =>
  findings.flatMap((f) => f.faults).sort((a, b) => ORDER.indexOf(a.step) - ORDER.indexOf(b.step));
export const firstFault = (findings: Finding[]): Fault | undefined => faultsInOrder(findings)[0];

function reason(r: Placed, policy: Policy): string {
  switch (r.fate) {
    case "nothing": return "No rule saw anything to write down in this line.";
    case "unwritten": return `The line holds a ${r.kind}, and this setting does not write those down.`;
    case "closed": return "A later note on the same subject closed it, though it still holds.";
    case "limited": return "A limit the member set on this subject kept it out.";
    case "unranked":
      return r.score < SCORE_FLOOR
        ? `It scored ${r.score.toFixed(3)}. Notes under ${SCORE_FLOOR.toFixed(3)} are not picked.`
        : `It ranked number ${r.rank}, and only ${policy.notes} are picked.`;
    default: return `It was picked, but its ${r.tokens} tokens no longer fitted in the room of ${policy.room}.`;
  }
}

/**
 * Walks each labelled line through the four steps. When a step loses it, that step is repaired by hand and the
 * case is run again, so a second fault behind the first one shows too.
 * `withCause` is the same recall, run as if the line behind each ban had been written down.
 */
export function diagnose(rows: Row[], policy: Policy, labels: Label[], withCause: Row[]): Finding[] {
  const now = place(rows, policy);
  return labels.map((label) => {
    const faults: Fault[] = [];
    const at = (list: Placed[]) => list.find((r) => r.lineId === label.lineId);
    if (label.want === "need") {
      const forced = none();
      let list = now;
      for (let guard = 0; guard < 4; guard++) {
        const r = at(list);
        if (!r || r.fate === "in") break;
        const step = STEP_OF[r.fate];
        faults.push({ step, lineId: r.lineId, why: reason(r, policy) });
        forced[step].add(r.lineId);
        list = place(rows, policy, forced);
      }
    } else if (at(now)?.fate === "in") {
      const cause = now.find((r) => r.lineId === label.because);
      const isLimit = cause?.kind === "limit";
      if (cause && !cause.kept) {
        const what = cause.kind === null ? "no rule saw anything to write down in it" : `this setting does not write a ${cause.kind} down`;
        faults.push({ step: "write", lineId: cause.lineId, why: `The member said so, but ${what}.` });
      }
      if (!faults.length || at(place(withCause, policy))?.fate === "in") {
        const why = isLimit
          ? "The limit was written down, but on another subject than this note."
          : policy.update === "keep"
            ? "The old note was left open. This setting never closes one."
            : "The old note was left open. The newer line has no word for a change, or is on another subject.";
        faults.push({ step: "update", lineId: label.lineId, why });
      }
    }
    return { ...label, ok: faults.length === 0, faults };
  });
}
