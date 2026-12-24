import { lookupBy, type LookupError } from "./engine/lookup";
import { reconcile } from "./engine/plan";
import { parseText, readFile, type FileRead } from "./engine/read";
import type { Answers, FileKind, Mapping, Plan, Rules } from "./engine/types";
import { EXPORTS, SAMPLE } from "./sample";

export interface SourceFile {
  name: string;
  text: string;
  mapping: Mapping;
}
export interface Work {
  files: Record<FileKind, SourceFile>;
  answers: Answers;
  rules: Rules;
  /** The work as it stood before "Mark this run as printed", so that it can be taken back. */
  before: Omit<Work, "before"> | null;
}
export type Problem = { kind: FileKind; text: string };

const file = (name: string, text: string): SourceFile => ({ name, text, mapping: {} });
export const fresh = (): Work => ({
  files: {
    registration: file(EXPORTS.monday.label, SAMPLE.registration),
    client: file("Client's list, Monday", SAMPLE.client),
    printed: file("Print file of Friday 14:05", SAMPLE.printed),
  },
  answers: {},
  rules: { titleReprint: "client", titleFrom: "client" },
  before: null,
});

/** The files that still hold the sample while another one has been replaced: comparing those makes no sense. */
export function leftOver(w: Work): FileKind[] {
  const exports: string[] = Object.values(EXPORTS).map((x) => x.text);
  const own = !exports.includes(w.files.registration.text) && !w.files.registration.name.endsWith("(edited)");
  const ownPrint = w.files.printed.text !== SAMPLE.printed && !w.before && !w.files.printed.name.endsWith("(edited)");
  if (!own && !ownPrint) return [];
  return (["registration", "client", "printed"] as const).filter((k) => (k === "registration" ? !own : w.files[k].text === SAMPLE[k]));
}

const KEY = "badge-run";
export function restore(): Work {
  try {
    const w = JSON.parse(sessionStorage.getItem(KEY) ?? "") as Work;
    if (w.files.registration.text !== undefined && w.files.client.mapping && w.files.printed.mapping && w.answers && w.rules) return w;
  } catch {
    // Nothing kept in this tab, or something unreadable: start from the sample.
  }
  return fresh();
}
export function keep(w: Work): void {
  try {
    sessionStorage.setItem(KEY, JSON.stringify(w));
  } catch {
    // A full or blocked store only costs the reload.
  }
}

export const MAX_ROWS = 5000;
export interface Result {
  reads: { registration: FileRead<"registration">; client: FileRead<"client">; printed: FileRead<"printed"> };
  problems: Problem[];
  plan: Plan | null;
  lookup: LookupError[];
  /** The same with the confirmation number as the key. */
  lookupByNumber: LookupError[];
}

export function compute(w: Work): Result {
  const read = <K extends FileKind>(kind: K) => readFile(kind, parseText(w.files[kind].text), w.files[kind].mapping);
  const reads = { registration: read("registration"), client: read("client"), printed: read("printed") };
  const problems: Problem[] = [];
  for (const kind of ["registration", "client", "printed"] as const) {
    // No client's list, or nothing printed yet, is a normal state. No registrations is not.
    if (reads[kind].problem && (kind === "registration" || w.files[kind].text.trim())) problems.push({ kind, text: reads[kind].problem });
    else if (reads[kind].rows.length > MAX_ROWS) problems.push({ kind, text: `${reads[kind].rows.length} rows. This page takes up to ${MAX_ROWS} in one file.` });
  }
  if (problems.length) return { reads, problems, plan: null, lookup: [], lookupByNumber: [] };
  const plan = planOf(reads, w);
  const by = (key: "email" | "conf") => lookupBy(key, reads.registration.rows, reads.printed.rows, plan);
  return { reads, problems, plan, lookup: by("email"), lookupByNumber: by("conf") };
}

function planOf(reads: Result["reads"], w: Pick<Work, "answers" | "rules">): Plan {
  return reconcile({
    registration: reads.registration.rows, client: reads.client.rows, printed: reads.printed.rows,
    unreadable: { registration: reads.registration.unreadable.length, printed: reads.printed.unreadable.length },
    answers: w.answers, rules: w.rules,
  });
}

/** What an answer would do to the four piles, worked out by running the comparison with it. */
export function effectOf(r: Result, w: Work, question: string, value: string): string {
  const after = planOf(r.reads, { rules: w.rules, answers: { ...w.answers, [question]: value } });
  const now = r.plan!.counts, parts: string[] = [];
  const words = { new: "to print", reprint: "to reprint", pull: "to pull", leave: "left as it is" } as const;
  for (const k of Object.keys(words) as (keyof typeof words)[]) {
    const d = after.counts[k] - now[k];
    if (d > 0) parts.push(`${d} ${words[k]}`);
  }
  if (after.questions.some((q) => !r.plan!.questions.some((x) => x.id === q.id))) parts.push("one more question");
  return parts.join(", ") || "nothing to print or pull";
}

export function clientMessage(plan: Plan): string {
  const n = plan.questions.length;
  if (!n) return "";
  return [`Before we print the last badges we need ${n === 1 ? "one answer" : `${n} answers`} from you:`, "", ...plan.questions.map((q, i) => `${i + 1}. ${q.toClient}`), "",
    "Until we hear from you we keep these badges aside at the registration desk."].join("\n");
}
