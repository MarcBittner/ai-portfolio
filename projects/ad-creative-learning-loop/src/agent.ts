import { BRAND, channel, HOOKS, type ChannelId } from "./brand.ts";
import { findLessons, mergeLessons, type Lesson, type Observed } from "./learn.ts";
import { chat, type Reply } from "./llm.ts";
import { planBatch, priorWinners, templateLine, type Slot } from "./planner.ts";
import { METRIC, simulate, type Result } from "./simulate.ts";
import { checkVariant, citesProof, type Variant } from "./variant.ts";

export interface Batch {
  round: number;
  channel: ChannelId;
  slots: Slot[];
  variants: Variant[];
  results: Result[] | null;
  model: { tier: string; label: string } | null;
}

export interface LogEntry {
  at: number;
  step: "plan" | "write" | "check" | "run" | "learn" | "review";
  text: string;
  detail?: string;
}

export interface Session {
  batches: Batch[];
  lessons: Lesson[];
  log: LogEntry[];
}

export type Chat = (system: string, prompt: string, visitor: string, maxTokens: number) => Promise<Reply | null>;

export function newSession(): Session {
  return { batches: [], lessons: [], log: [] };
}

function note(s: Session, step: LogEntry["step"], text: string, detail?: string) {
  s.log.push({ at: Date.now(), step, text, detail });
  if (s.log.length > 200) s.log.splice(0, s.log.length - 200);
}

export function observed(s: Session): Observed[] {
  const out: Observed[] = [];
  for (const b of s.batches) {
    if (!b.results) continue;
    b.variants.forEach((v, i) => out.push({ variant: v, result: b.results![i] }));
  }
  return out;
}

export function brandBrief(): string {
  return [
    `Brand: ${BRAND.name}. ${BRAND.oneLine}`,
    `Voice: ${BRAND.voice.join("; ")}.`,
    `Facts you may use (no other numbers): ${BRAND.facts.join("; ")}.`,
    `Customer quotes: ${BRAND.proof.join(" ")}`,
    `Never say: ${BRAND.banned.join(", ")}.`,
  ].join("\n");
}

export function buildPrompt(ch: ChannelId, slots: Slot[], s: Session): string {
  const c = channel(ch);
  const approved = s.lessons.filter((l) => l.channel === ch && l.status === "approved");
  const winners = priorWinners(ch, observed(s));
  const lines = [
    brandBrief(),
    "",
    `Channel: ${c.name}. Write the ${c.field}. Max ${c.limit} characters. ${c.note}.`,
  ];
  if (approved.length) lines.push("", "What past results taught us (approved by the team):", ...approved.map((l) => `- ${l.text}`));
  if (winners.length) lines.push("", "Best lines so far:", ...winners.map((w) => `- "${w.variant.text}"`));
  lines.push("", `Write ${slots.length} ad lines a customer would read, one per angle:`);
  slots.forEach((sl, i) => {
    const h = HOOKS.find((x) => x.id === sl.hook)!;
    const asset = BRAND.assets.find((a) => a.id === sl.asset)!;
    lines.push(`Angle ${i + 1}: ${h.desc.toLowerCase()}${sl.cite ? ", and mention the 4.7-star rating" : ""}. Shown over: ${asset.label.toLowerCase()}.`);
  });
  lines.push("", `Reply with only ${slots.length} lines in this format, the ad text itself, not a description of it:`, ...slots.map((_, i) => `${i + 1}. <ad text>`));
  return lines.join("\n");
}

export function parseLines(text: string, n: number): string[] {
  const out: string[] = [];
  for (const raw of text.split("\n")) {
    const m = raw.trim().match(/^(\d)[.)]\s*(.+)$/);
    if (!m) continue;
    const i = Number(m[1]) - 1;
    if (i >= 0 && i < n && out[i] === undefined) out[i] = m[2].trim().replace(/^["“](.*)["”]$/, "$1").trim();
  }
  return Array.from({ length: n }, (_, i) => out[i] ?? "");
}

export function echoesBrief(line: string): boolean {
  const t = line.toLowerCase();
  return /\bangle\b|\bhook\b|shown over|<ad text>|ad text/.test(t) || HOOKS.some((h) => t.includes(h.desc.toLowerCase()));
}

function fallbackLine(ch: ChannelId, sl: Slot, round: number, i: number): string {
  let t = templateLine(ch, sl.hook, round, i);
  const suffix = " 4.7 stars from 2,300 reviews.";
  if (sl.cite && !citesProof(t) && t.length + suffix.length <= channel(ch).limit) t += suffix;
  return t;
}

export async function writeBatch(s: Session, ch: ChannelId, opts: { useModel: boolean; visitor: string; llm?: Chat }): Promise<Batch> {
  const open = s.batches.find((b) => b.channel === ch && !b.results);
  if (open) return open;
  const round = s.batches.filter((b) => b.channel === ch).length + 1;
  const slots = planBatch(ch, observed(s), s.lessons, round);
  note(s, "plan", `${channel(ch).name}, batch ${round}: ${slots.map((sl) => `${sl.hook} (${sl.why})`).join(" · ")}`);

  let lines: string[] = slots.map(() => "");
  let model: Batch["model"] = null;
  if (opts.useModel) {
    const prompt = buildPrompt(ch, slots, s);
    const reply = await (opts.llm ?? chat)(
      "You write short ad copy. Follow the brand facts exactly. Output only the numbered lines.",
      prompt,
      opts.visitor,
      220,
    );
    if (reply) {
      model = { tier: reply.tier, label: reply.label };
      lines = parseLines(reply.text, slots.length);
      note(s, "write", `Model wrote the lines (${reply.label}${reply.tier ? `, ${reply.tier} tier` : ""}).`, `PROMPT\n${prompt}\n\nREPLY\n${reply.text}`);
    } else {
      note(s, "write", "Model unavailable: using the template writer for this batch.", prompt);
    }
  } else {
    note(s, "write", "Fast mode: the template writer wrote this batch, no model call.");
  }

  const variants: Variant[] = slots.map((sl, i) => {
    const id = `${ch}-${round}-${i + 1}`;
    const candidate = { channel: ch, hook: sl.hook, text: lines[i], asset: sl.asset };
    if (lines[i]) {
      const chk = checkVariant(candidate);
      if (echoesBrief(lines[i])) {
        chk.problems.unshift("copied the instructions instead of writing an ad");
        chk.ok = false;
      }
      if (chk.ok) {
        note(s, "check", `Line ${i + 1} passed: brand facts, banned claims, length.`);
        return { id, ...candidate, text: lines[i].trim(), writer: "model" as const };
      }
      note(s, "check", `Line ${i + 1} rejected: ${chk.problems.join("; ")}. Template line used instead.`, lines[i]);
      return { id, ...candidate, text: fallbackLine(ch, sl, round, i), writer: "planner" as const, note: `model line rejected: ${chk.problems[0]}` };
    }
    return { id, ...candidate, text: fallbackLine(ch, sl, round, i), writer: "planner" as const };
  });
  const batch: Batch = { round, channel: ch, slots, variants, results: null, model };
  s.batches.push(batch);
  return batch;
}

export function runBatch(s: Session, ch: ChannelId): Batch {
  const b = s.batches.find((x) => x.channel === ch && !x.results);
  if (!b) throw new Error("no batch waiting to run");
  b.results = b.variants.map((v) => simulate(v, b.round));
  const m = METRIC[ch];
  const best = b.results.reduce((a, r) => (r.rate > a.rate ? r : a));
  note(s, "run", `Batch ${b.round} ran: best ${m.rate} ${(best.rate * 100).toFixed(2)}% (${b.variants.find((v) => v.id === best.variantId)!.hook} hook).`);
  const found = findLessons(ch, observed(s));
  const before = new Set(s.lessons.map((l) => `${l.id}:${l.direction}`));
  s.lessons = mergeLessons(s.lessons, found);
  const fresh = found.filter((f) => !before.has(`${f.id}:${f.direction}`));
  note(s, "learn", fresh.length ? `${fresh.length} new lesson(s) proposed for review.` : "No new lesson clears the bar yet (at least 2 ads each side, 1.2x lift, every ad on the same side of the median).");
  return b;
}

export function review(s: Session, id: string, status: "approved" | "rejected"): Lesson {
  const l = s.lessons.find((x) => x.id === id);
  if (!l) throw new Error("unknown lesson");
  l.status = status;
  note(s, "review", `${status === "approved" ? "Approved" : "Rejected"}: ${l.text}`);
  return l;
}

export function trend(s: Session, ch: ChannelId): { round: number; mean: number; best: number }[] {
  return s.batches
    .filter((b) => b.channel === ch && b.results)
    .map((b) => {
      const rates = b.results!.map((r) => r.rate);
      return { round: b.round, mean: rates.reduce((a, x) => a + x, 0) / rates.length, best: Math.max(...rates) };
    });
}
