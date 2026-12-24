import { pathOf } from "./evidence";
import type { Change, Data } from "./types";

export interface CompareResult { ok: boolean; why: string; touched: string[]; unnamed: string[]; missing: string[]; internal: string[] }

const MARKED = /^\s*(?:[+\-~*]+|(?:added|removed|deleted|modified|changed)\b:?)\s*([^\s,;:]+)/i;
/** A line such as "TAG register 1 -> 2" is a change too, with or without a mark. */
const ARROW = /^\s*([^\s,;:]+).*->/;
const STATED = /\b(\d+)\s+(?:tags?|points?|registers?)\s+(?:were\s+)?changed\b/i;
const equipment = (tag: string) => tag.slice(0, Math.max(0, tag.lastIndexOf(".")));

/**
 * Reads a before/after compare. It may only shrink what a change voids when each changed tag can be traced:
 * a known point voids itself, an internal tag voids its whole equipment, anything else proves nothing.
 * A point the change record names stays void also when the report does not show it.
 */
export function readCompare(d: Data, change: Change, text: string): CompareResult {
  const no = (why: string): CompareResult => ({ ok: false, why, touched: [], unnamed: [], missing: [], internal: [] });
  const words = new Set(text.split(/[^A-Za-z0-9._-]+/).map((w) => w.replace(/^\.+|\.+$/g, "")));
  if (!words.has(change.on)) return no(`This text does not name ${change.on}, the part that was changed.`);

  const parts = new Map(d.parts.filter((p) => p.gate === change.gate).map((p) => [p.id, p]));
  const known = new Set(d.points.filter((p) => p.gate === change.gate).map((p) => p.id));
  const behind = d.points.filter((p) => p.gate === change.gate && pathOf(parts, p.on).includes(change.on)).map((p) => p.id);
  const touched = new Set(behind.filter((id) => words.has(id)));
  const internal: string[] = [], unknown: string[] = [];
  let marked = 0;
  for (const line of text.split(/\r?\n/)) {
    const tag = (MARKED.exec(line) ?? ARROW.exec(line))?.[1];
    if (!tag || /^[-=+~*_]+$/.test(tag)) continue;
    marked++;
    if (known.has(tag)) continue;
    const same = equipment(tag) ? behind.filter((id) => id.startsWith(`${equipment(tag)}.`)) : [];
    if (same.length) { internal.push(tag); same.forEach((id) => touched.add(id)); } else unknown.push(tag);
  }
  if (!marked) return no("No changed tag was found. Each changed line starts with +, -, ~ or a word such as Modified.");
  const stated = Number(STATED.exec(text)?.[1] ?? marked);
  if (stated !== marked) return no(`The report says ${stated} changed, but ${marked} changed ${marked === 1 ? "line was" : "lines were"} found. Paste the whole report.`);
  if (unknown.length) return no(`${unknown.join(", ")} cannot be traced to a point on the list, so the change keeps voiding everything behind ${change.on}.`);
  const missing = change.touched.filter((id) => behind.includes(id) && !touched.has(id));
  const list = behind.filter((id) => touched.has(id) || missing.includes(id));
  return { ok: true, why: "", touched: list, unnamed: list.filter((id) => !change.touched.includes(id)), missing, internal };
}
