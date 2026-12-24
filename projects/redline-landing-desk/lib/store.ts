import { db } from "./db";
import { draft } from "./draft";
import { trackedDocx } from "./docx";
import { compareDocs } from "./engine/compare";
import { evaluate } from "./engine/evaluate";
import { applyFix, FixError, reword } from "./engine/fix";
import { find, numbers } from "./engine/numbering";
import { DraftError, prepare, rebind } from "./engine/prepare";
import { clean, render } from "./engine/refs";
import type { Doc, Op, Verdict } from "./engine/types";
import { verdictView } from "./engine/verdict-view";
import type { Prisma } from "./generated/client";
import { COLLEAGUE, SEED_REDLINES, seedVersions, TITLE } from "./seed";
import type { View } from "./view";

type Tx = Prisma.TransactionClient;

/** The request was understood and turned down. 409 = the contract moved on; 422 = the change itself is not acceptable. */
export class Refused extends Error {
  constructor(readonly status: 404 | 409 | 422, message: string) {
    super(message);
  }
}

const KEEP_HOURS = 6;
const MAX_WORKSPACES = 400;
const MAX_VERSIONS = 60;
const MAX_REDLINES = 40;
const json = (v: unknown) => v as Prisma.InputJsonValue;

async function seed(tx: Tx, id: string): Promise<void> {
  const versions = seedVersions();
  await tx.version.createMany({
    data: versions.map((v, i) => ({ workspaceId: id, number: i + 1, kind: "seed" as const, author: v.author, note: v.note, clauses: json(v.doc) })),
  });
  await tx.redline.createMany({
    data: SEED_REDLINES.map((r, i) => ({
      id: crypto.randomUUID(), workspaceId: id, position: i + 1, title: r.title, instruction: r.instruction,
      draftedBy: "Assistant", draftedOn: 1, ops: json(prepare(versions[0].doc, 1, r.draft)),
    })),
  });
}

export async function createWorkspace(): Promise<string> {
  const id = crypto.randomUUID();
  await db().workspace.deleteMany({ where: { touchedAt: { lt: new Date(Date.now() - KEEP_HOURS * 3600_000) } } });
  const extra = await db().workspace.findMany({ orderBy: { touchedAt: "desc" }, skip: MAX_WORKSPACES, select: { id: true } });
  if (extra.length) await db().workspace.deleteMany({ where: { id: { in: extra.map((w) => w.id) } } });
  await db().$transaction(async (tx) => {
    await tx.workspace.create({ data: { id } });
    await seed(tx, id);
  });
  return id;
}

export async function workspaceExists(id: string): Promise<boolean> {
  const { count } = await db().workspace.updateMany({ where: { id }, data: { touchedAt: new Date() } });
  return count > 0;
}

/** Every write to a matter waits its turn on the workspace row, so a version is only ever built on the latest one. */
async function locked<T>(id: string, fn: (tx: Tx) => Promise<T>): Promise<T> {
  return db().$transaction(async (tx) => {
    const rows = await tx.$queryRaw<unknown[]>`SELECT id FROM workspace WHERE id = ${id}::uuid FOR UPDATE`;
    if (!rows.length) throw new Refused(404, "This matter was cleared. Reload the page for a fresh one.");
    return fn(tx);
  });
}

type VersionRow = Prisma.VersionGetPayload<object>;
type RedlineRow = Prisma.RedlineGetPayload<object>;
interface Matter {
  versions: VersionRow[];
  version: number;
  current: Doc;
  at: (v: number) => Doc;
}
const docOf = (v: VersionRow) => v.clauses as unknown as Doc;
const opsOf = (r: RedlineRow) => r.ops as unknown as Op[];

async function matter(tx: Tx, workspaceId: string): Promise<Matter> {
  const versions = await tx.version.findMany({ where: { workspaceId }, orderBy: { number: "asc" } });
  const last = versions[versions.length - 1];
  return { versions, version: last.number, current: docOf(last), at: (n) => docOf(versions[n - 1] ?? last) };
}
const judge = (m: Matter, r: RedlineRow): Verdict =>
  evaluate({ ops: opsOf(r), instruction: r.ownWords ? "" : r.instruction, at: m.at, current: m.current });

/** Which later version touched a clause, so that a conflict can name who to talk to. */
function changedSince(m: Matter, clauseId: string | undefined, base: number): string | undefined {
  if (!clauseId) return undefined;
  const text = (n: number) => find(m.at(n), clauseId)?.text;
  const hit = m.versions.find((v) => v.number > base && text(v.number) !== text(v.number - 1));
  return hit && `Version ${hit.number}, ${hit.author}: ${hit.note}`;
}

export async function view(workspaceId: string, tx: Tx = db()): Promise<View> {
  const m = await matter(tx, workspaceId);
  const redlines = await tx.redline.findMany({ where: { workspaceId }, orderBy: { position: "asc" } });
  const events = await tx.event.findMany({ where: { workspaceId }, orderBy: { id: "desc" }, take: 30 });
  const n = numbers(m.current);
  return {
    title: TITLE,
    version: m.version,
    modelConnected: Boolean(process.env.LLM_GATEWAY_URL),
    clauses: m.current.map((c) => ({ id: c.id, depth: c.depth, number: n.get(c.id)!, heading: c.heading, text: render(c.text, n) })),
    sinceFirst: compareDocs(m.at(1), m.current),
    redlines: redlines.map((r) => {
      const v = r.status === "pending" ? verdictView(judge(m, r), opsOf(r), m.current) : null;
      v?.findings.forEach((f) => {
        const op = opsOf(r).find((o) => o.kind !== "insert" && o.clauseId === f.clauseId);
        if (op && ["conflict", "sentence", "gone"].includes(f.kind)) f.since = changedSince(m, f.clauseId, op.base);
      });
      return {
        id: r.id, title: r.title, instruction: r.instruction, draftedBy: r.draftedBy, draftedOn: r.draftedOn,
        state: r.status, landedVersion: r.landedVersion, verdict: v,
      };
    }),
    versions: m.versions.map((v) => ({ number: v.number, author: v.author, note: v.note, kind: v.kind })),
    events: events.map((e) => ({ id: String(e.id), at: e.at.toISOString(), actor: e.actor, text: e.text })),
    canUndo: ["landing", "edit"].includes(m.versions[m.versions.length - 1].kind),
  };
}

const isId = (s: string) => /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/.test(s);

async function pending(tx: Tx, workspaceId: string, id: string): Promise<RedlineRow> {
  const r = isId(id) && await tx.redline.findFirst({ where: { workspaceId, id } });
  if (!r) throw new Refused(404, "This redline is gone: the sample was reset or the desk was restarted. The page now shows the sample as it is.");
  if (r.status !== "pending") throw new Refused(409, r.status === "landed" ? `Already landed, in version ${r.landedVersion}.` : "This redline was dismissed.");
  return r;
}
function onVersion(m: Matter, expected: number): void {
  if (m.version !== expected)
    throw new Refused(409, `The contract moved to version ${m.version} while you were looking at version ${expected}. The checks have been run again: look before you land.`);
}
const log = (tx: Tx, workspaceId: string, actor: string, text: string) => tx.event.create({ data: { workspaceId, actor, text } });

async function addVersion(tx: Tx, workspaceId: string, m: Matter, v: { kind: "edit" | "landing" | "undo"; author: string; note: string; doc: Doc; redlineId?: string }) {
  if (m.version >= MAX_VERSIONS) throw new Refused(422, `This demo keeps ${MAX_VERSIONS} versions. Press Reset sample data to go on.`);
  await tx.version.create({
    data: { workspaceId, number: m.version + 1, kind: v.kind, author: v.author, note: v.note, clauses: json(v.doc), redlineId: v.redlineId },
  });
  return m.version + 1;
}

export async function land(workspaceId: string, id: string, expected: number, confirmed: string[]): Promise<View> {
  return locked(workspaceId, async (tx) => {
    const r = await pending(tx, workspaceId, id);
    const m = await matter(tx, workspaceId);
    onVersion(m, expected);
    const v = judge(m, r);
    if (v.status === "done") throw new Refused(422, "The contract already says this.");
    const open = v.findings.filter((f) => f.level !== "confirm" || !confirmed.includes(f.key));
    if (open.length) throw new Refused(422, `Not landed. ${open.map((f) => f.title).join(". ")}.`);
    const number = await addVersion(tx, workspaceId, m, { kind: "landing", author: "You", note: `Landed: ${r.title}`, doc: v.after, redlineId: id });
    await tx.redline.update({ where: { id }, data: { status: "landed", landedVersion: number } });
    const extra = [
      v.moved.length && `References corrected: ${v.moved.map((x) => `${x.drafted} to ${x.now}`).join(", ")}.`,
      v.followed.length && `References followed in clause ${v.followed.map((f) => f.number).join(", ")}.`,
      v.findings.length && `Confirmed: ${v.findings.map((f) => f.title).join("; ")}.`,
    ].filter(Boolean);
    await log(tx, workspaceId, "You", [`Landed “${r.title}” as version ${number}.`, ...extra].join(" "));
    return view(workspaceId, tx);
  });
}

export type Revision =
  | { how: "fix"; key: string; target?: string }
  | { how: "words"; clauseId: string; text: string };

export async function revise(workspaceId: string, id: string, expected: number, by: Revision): Promise<View> {
  return locked(workspaceId, async (tx) => {
    const r = await pending(tx, workspaceId, id);
    const m = await matter(tx, workspaceId);
    onVersion(m, expected);
    const ctx = { at: m.at, current: m.current, version: m.version };
    let ops: Op[];
    let what: string;
    if (by.how === "words") {
      if (!clean(by.text).trim()) throw new Refused(422, "The clause cannot be empty.");
      ops = reword(opsOf(r), by.clauseId, by.text, ctx);
      what = "reworded by hand";
    } else {
      const f = judge(m, r).findings.find((x) => x.key === by.key);
      if (!f?.fix) throw new Refused(409, "That finding no longer applies. The checks have been run again.");
      ops = applyFix({ ops: opsOf(r), fix: f.fix, target: by.target && clean(by.target), ...ctx });
      what = `settled: ${f.title}`;
    }
    await tx.redline.update({ where: { id }, data: { ops: json(ops), ownWords: r.ownWords || by.how === "words" } });
    await log(tx, workspaceId, "You", `“${r.title}” ${what}.`);
    return view(workspaceId, tx);
  });
}

export async function setAside(workspaceId: string, id: string, dismiss: boolean): Promise<View> {
  if (!isId(id)) throw new Refused(404, "This redline is not here.");
  return locked(workspaceId, async (tx) => {
    const { count } = await tx.redline.updateMany({
      where: { workspaceId, id, status: dismiss ? "pending" : "dismissed" }, data: { status: dismiss ? "dismissed" : "pending" },
    });
    if (!count) throw new Refused(409, "Someone already dealt with this redline.");
    const r = await tx.redline.findUniqueOrThrow({ where: { id } });
    await log(tx, workspaceId, "You", `${dismiss ? "Dismissed" : "Put back"} “${r.title}”.`);
    return view(workspaceId, tx);
  });
}

async function addRedline(tx: Tx, workspaceId: string, r: { title: string; instruction: string; draftedBy: string; draftedOn: number; ops: Op[]; ownWords: boolean }): Promise<string> {
  const position = await tx.redline.count({ where: { workspaceId } });
  if (position >= MAX_REDLINES) throw new Refused(422, `This demo keeps ${MAX_REDLINES} redlines. Press Reset sample data to go on.`);
  const id = crypto.randomUUID();
  await tx.redline.create({ data: { ...r, id, workspaceId, position: position + 1, ops: json(r.ops) } });
  return id;
}

/** The draft is written outside the lock: a slow model must not hold up a colleague's edit. */
export async function requestRedline(workspaceId: string, wish: string): Promise<{ view: View; redlineId: string; note: string }> {
  const instruction = clean(wish);
  const m = await matter(db(), workspaceId);
  const d = await draft(m.current, m.version, instruction);
  return locked(workspaceId, async (tx) => {
    const redlineId = await addRedline(tx, workspaceId, { title: clean(d.title), instruction, draftedBy: d.by, draftedOn: m.version, ops: d.ops, ownWords: false });
    await log(tx, workspaceId, d.by, `Drafted “${clean(d.title)}” on version ${m.version}.`);
    return { view: await view(workspaceId, tx), redlineId, note: d.note };
  });
}

/**
 * A hand edit is a redline too. It is saved at once when nothing stands in its way; otherwise it waits in the
 * queue with the reason, and the writer loses nothing.
 */
export async function editClause(workspaceId: string, clauseId: string, base: number, text: string, who: "You" | typeof COLLEAGUE): Promise<{ view: View; redlineId?: string; saved: boolean }> {
  return locked(workspaceId, async (tx) => {
    const m = await matter(tx, workspaceId);
    if (base < 1 || base > m.version) throw new Refused(409, "That version is not in this matter. The page now shows the latest one.");
    const was = find(m.at(base), clauseId);
    if (!was) throw new Refused(404, "That clause is not in the version you were editing.");
    const words = clean(text).trim();
    const number = numbers(m.at(base)).get(clauseId)!;
    if (!words) throw new Refused(422, `To take the clause out, ask for a redline: delete clause ${number}.`);
    const ops: Op[] = [{ kind: "rewrite", base, clauseId, text: rebind(was.text, words, m.at(base)) }];
    const v = evaluate({ ops, instruction: "", at: m.at, current: m.current });
    if (v.status === "done") return { view: await view(workspaceId, tx), saved: true };
    if (v.status === "ready") {
      const note = `Clause ${numbers(m.current).get(clauseId)} edited by hand`;
      const n = await addVersion(tx, workspaceId, m, { kind: "edit", author: who, note, doc: v.after });
      await log(tx, workspaceId, who, `${note}, version ${n}.`);
      return { view: await view(workspaceId, tx), saved: true };
    }
    const redlineId = await addRedline(tx, workspaceId, {
      title: `Edit to clause ${number}`, instruction: `Hand edit to clause ${number}`, draftedBy: who, draftedOn: base, ops, ownWords: true,
    });
    await log(tx, workspaceId, who, `Edit to clause ${number} is waiting: ${v.findings[0].title}.`);
    return { view: await view(workspaceId, tx), redlineId, saved: false };
  });
}

/** Goes back by adding a version, never by removing one. An undone redline returns to the queue. */
export async function undo(workspaceId: string, expected: number): Promise<View> {
  return locked(workspaceId, async (tx) => {
    const m = await matter(tx, workspaceId);
    onVersion(m, expected);
    const last = m.versions[m.versions.length - 1];
    if (last.kind !== "landing" && last.kind !== "edit") throw new Refused(409, "There is nothing to undo.");
    const n = await addVersion(tx, workspaceId, m, { kind: "undo", author: "You", note: `Undid version ${m.version}`, doc: m.at(m.version - 1) });
    if (last.redlineId) await tx.redline.update({ where: { id: last.redlineId }, data: { status: "pending", landedVersion: null } });
    await log(tx, workspaceId, "You", `Undid version ${last.number}. The contract is as it was in version ${last.number - 1}, now version ${n}.`);
    return view(workspaceId, tx);
  });
}

export async function reset(workspaceId: string): Promise<View> {
  return locked(workspaceId, async (tx) => {
    await tx.event.deleteMany({ where: { workspaceId } });
    await tx.redline.deleteMany({ where: { workspaceId } });
    await tx.version.deleteMany({ where: { workspaceId } });
    await seed(tx, workspaceId);
    return view(workspaceId, tx);
  });
}

export async function exportDocx(workspaceId: string): Promise<{ file: Uint8Array; version: number }> {
  const m = await matter(db(), workspaceId);
  return { file: trackedDocx(TITLE, m.at(1), m.current, new Date()), version: m.version };
}

export { DraftError, FixError };
