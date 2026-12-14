import { norm } from "./contract.ts";
import { check } from "./contract.ts";
import type { Verdict } from "./contract.ts";
import { run } from "./extract.ts";
import type { Row } from "./extract.ts";
import { descendants, parse, select, text } from "./html.ts";
import type { El } from "./html.ts";
import { chat } from "./llm.ts";
import type { SourceDef, Spec } from "./sources.ts";

export interface Proposal {
  spec: Spec;
  by: "model" | "rules";
  tier: string;
  label: string;
  verdict: Verdict;
  preview: Row[];
  note: string;
}

const sig = (e: El): string => e.tag + (e.attrs.class ? "." + e.attrs.class.split(/\s+/).filter(Boolean).join(".") : "");

function selectorsFor(e: El): string[] {
  const out: string[] = [];
  for (const c of (e.attrs.class ?? "").split(/\s+/).filter(Boolean)) out.push(`${e.tag}.${c}`);
  for (const [k, v] of Object.entries(e.attrs)) if (k.startsWith("data-") && v) out.push(`${e.tag}[${k}=${v}]`);
  out.push(e.tag);
  return out;
}

export function induceHtml(page: string, source: SourceDef, lastGood: Row[]): Spec | null {
  const doc = parse(page);
  const all = descendants(doc);
  const first = lastGood[0];
  if (!first) return null;
  const fields = Object.keys(source.fieldKinds);
  const hit = (f: string): { el: El; attr?: string }[] => {
    const want = norm(source.fieldKinds[f], first[f]);
    const out: { el: El; attr?: string }[] = [];
    for (const el of all) {
      for (const [k, v] of Object.entries(el.attrs)) if (k !== "class" && norm(source.fieldKinds[f], v) === want) out.push({ el, attr: k });
      if (!el.children.length && norm(source.fieldKinds[f], text(el)) === want) out.push({ el });
    }
    return out;
  };
  const hits = Object.fromEntries(fields.map((f) => [f, hit(f)]));
  if (fields.some((f) => !hits[f].length)) return null;
  for (const seed of hits[fields[0]]) {
    for (let anc = seed.el.parent; anc && anc.tag !== "#root"; anc = anc.parent) {
      const rowSig = sig(anc);
      const rowSel = rowSig;
      const rows = select(doc, rowSel);
      if (rows.length !== lastGood.length) continue;
      const spec: Spec = { kind: "html", row: rowSel, fields: {} };
      let good = true;
      for (const f of fields) {
        const inside = hits[f].find((h) => {
          for (let p: El | null = h.el; p; p = p.parent) if (p === anc) return true;
          return false;
        });
        if (!inside) {
          good = false;
          break;
        }
        const sel = inside.el === anc ? "&" : selectorsFor(inside.el).find((s) => select(anc, s).length === 1 && select(anc, s)[0] === inside.el);
        if (!sel) {
          good = false;
          break;
        }
        spec.fields[f] = inside.attr ? { sel, attr: inside.attr } : { sel };
      }
      if (!good) continue;
      const got = run(page, spec);
      const same = got.every((r, i) => fields.every((f) => norm(source.fieldKinds[f], r[f]) === norm(source.fieldKinds[f], lastGood[i]?.[f] ?? "")));
      if (same && got.length === lastGood.length) return spec;
    }
  }
  return null;
}

export function induceJson(page: string, source: SourceDef, lastGood: Row[], current: Spec): Spec | null {
  const rows = run(page, current);
  const spec: Spec = JSON.parse(JSON.stringify(current));
  for (const [f, kind] of Object.entries(source.fieldKinds)) {
    if (kind !== "price") continue;
    const now = rows.map((r) => Number(r[f])).filter((n) => n > 0).sort((a, b) => a - b);
    const before = lastGood.map((r) => Number(r[f])).filter((n) => n > 0).sort((a, b) => a - b);
    if (!now.length || !before.length) return null;
    const ratio = now[Math.floor(now.length / 2)] / before[Math.floor(before.length / 2)];
    const scale = [100, 1000, 0.01, 0.001].find((s) => Math.abs(ratio * (1 / s) - 1) < 0.35);
    if (!scale) return null;
    spec.fields[f].scale = (spec.fields[f].scale ?? 1) / scale;
    spec.fields[f].scale = +spec.fields[f].scale!.toFixed(6);
  }
  return spec;
}

function parseModelSpec(raw: string): Spec | null {
  const m = /\{[\s\S]*\}/.exec(raw);
  if (!m) return null;
  try {
    const s = JSON.parse(m[0]) as Spec;
    if (typeof s.row !== "string" || typeof s.fields !== "object" || !s.fields) return null;
    for (const f of Object.values(s.fields)) if (typeof f?.sel !== "string") return null;
    return { kind: "html", row: s.row, fields: s.fields };
  } catch {
    return null;
  }
}

export async function propose(page: string, source: SourceDef, current: Spec, lastGood: Row[], visitor: string): Promise<Proposal> {
  const finish = (spec: Spec, by: "model" | "rules", tier: string, label: string, note: string): Proposal => {
    const rows = run(page, spec);
    return { spec, by, tier, label, verdict: check(rows, source.fieldKinds, lastGood), preview: rows.slice(0, 3), note };
  };
  if (source.format === "json") {
    const spec = induceJson(page, source, lastGood, current);
    if (!spec) return { spec: current, by: "rules", tier: "offline", label: "rules", verdict: { ok: false, failures: ["no unit change explains the drift"] }, preview: [], note: "No repair found." };
    return finish(spec, "rules", "offline", "rule-based unit detection", "Compared the new median price with the last good batch and found a constant factor.");
  }
  const fields = Object.keys(source.fieldKinds);
  const system = "You repair web scrapers. Reply with one JSON object only: {\"row\":\"<css selector for one record>\",\"fields\":{\"<name>\":{\"sel\":\"<css selector inside the record>\",\"attr\":\"<optional attribute>\"}}}. Use only tag, .class, [attr=value] and descendant selectors.";
  const prompt = `Fields: ${fields.join(", ")}.\nExample record from the last good run: ${JSON.stringify(lastGood[0])}\nNew page (start):\n${page.slice(0, 1400)}`;
  const reply = await chat(system, prompt, "", visitor, 300);
  const modelSpec = reply.tier === "offline" ? null : parseModelSpec(reply.text);
  if (modelSpec) {
    const p = finish(modelSpec, "model", reply.tier, reply.label, "The model proposed selectors; the contract checked them.");
    if (p.verdict.ok) return p;
  }
  const spec = induceHtml(page, source, lastGood);
  const why = modelSpec ? "The model's selectors failed the contract, so " : reply.tier === "offline" ? "" : "The model's reply was not usable, so ";
  if (!spec) return { spec: current, by: "rules", tier: "offline", label: "rules", verdict: { ok: false, failures: ["no element on the new page matches last good values"] }, preview: [], note: why + "rule-based search found nothing." };
  return finish(spec, "rules", "offline", reply.tier === "offline" ? reply.label : `${reply.label}; rules used`, `${why}rules matched last good values to elements on the new page and derived selectors.`);
}
