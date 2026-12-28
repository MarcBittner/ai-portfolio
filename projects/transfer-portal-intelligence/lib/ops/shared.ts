import { advanceDay, resetVisitor } from "../state";
import { log, read, write, type BoardColumn, type Flag } from "../store";
import { isReal, type Ctx } from "../ui";
import type { Op } from "./index";

const t = (v: unknown, max = 200) => String(v ?? "").trim().slice(0, max);
const COLUMNS: BoardColumn[] = ["watching", "talking", "offer", "signed"];

/** Open reports are answered when a day goes by, the way a data desk works through them. */
async function settleFlags(c: Ctx, day: number) {
  const s = await read("flags");
  const open = s.items.filter((f) => f.status === "open" && f.day < day && !isReal(f.athleteId));
  if (!open.length) return;
  for (const f of open) { f.status = "fixed"; f.answeredDay = day; f.answer = "Checked with the school. You were right."; }
  await write(c, "flags", s);
  for (const f of open) await log({ ...c, day }, "Data desk", "fact", `${f.name}: ${f.field} now reads ${f.to} (was ${f.from}).`, f.athleteId);
}

export const shared: Record<string, Op> = {
  "day.advance": async (c) => {
    const day = await advanceDay(c.vid);
    await settleFlags(c, day);
    return { day };
  },
  "all.reset": async (c) => { await resetVisitor(c.vid); return {}; },
  "board.add": async (c, i) => {
    const id = t(i.id, 40), s = await read("board");
    if (!id || s.items.some((x) => x.id === id)) return {};
    s.items.unshift({ id, name: t(i.name, 80), pos: t(i.pos, 6), column: "watching", why: t(i.why, 200) || "Added from his page", by: t(i.by, 40) || "You", at: new Date().toISOString().slice(0, 10) });
    await write(c, "board", { items: s.items.slice(0, 120) });
    await log(c, "You", "board", `${t(i.name, 80)} added to the board: ${t(i.why, 200) || "from his page"}.`, id);
    return {};
  },
  "board.move": async (c, i) => {
    const s = await read("board"), it = s.items.find((x) => x.id === t(i.id, 40)), to = t(i.column, 12) as BoardColumn;
    if (it && COLUMNS.includes(to)) { it.column = to; if (i.why) it.why = t(i.why, 200); await write(c, "board", s); }
    return {};
  },
  "board.remove": async (c, i) => {
    const s = await read("board");
    await write(c, "board", { items: s.items.filter((x) => x.id !== t(i.id, 40)) });
    return {};
  },
  "flag.raise": async (c, i) => {
    const s = await read("flags");
    const f: Flag = { id: `f${Date.now().toString(36)}`, athleteId: t(i.id, 40), name: t(i.name, 80), field: t(i.field, 40), from: t(i.from, 80), to: t(i.to, 80), by: i.by === "player" ? "player" : "coach", day: c.day, status: "open" };
    if (!f.athleteId || !f.field || !f.to) return {};
    s.items = [f, ...s.items.filter((x) => !(x.athleteId === f.athleteId && x.field === f.field && x.status === "open"))].slice(0, 60);
    await write(c, "flags", s);
    await log(c, f.by === "player" ? f.name : "You", "fact", `${f.name}: ${f.field} reported as wrong (${f.from}, should be ${f.to}).`, f.athleteId);
    return f;
  },
  "flag.answer": async (c, i) => {
    const s = await read("flags"), f = s.items.find((x) => x.id === t(i.flag, 20));
    if (!f || f.status !== "open") return {};
    f.status = i.verdict === "keep" ? "kept" : "fixed"; f.answeredDay = c.day; f.answer = t(i.answer, 200) || (f.status === "fixed" ? "Checked with the school. You were right." : "The school confirmed the old value.");
    await write(c, "flags", s);
    await log(c, "Data desk", "fact", f.status === "fixed" ? `${f.name}: ${f.field} now reads ${f.to} (was ${f.from}).` : `${f.name}: ${f.field} stays ${f.from}. The school confirmed it.`, f.athleteId);
    return {};
  },
  "program.share": async (c, i) => { await write(c, "program", { shareNeeds: i.on === true }); return {}; },
};
