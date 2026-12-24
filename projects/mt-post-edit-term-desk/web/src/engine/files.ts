import { readTable } from "./glossary";
import type { Line, Locale } from "./types";

const NS = "urn:oasis:names:tc:xliff:document:1.2";
export const MAX_LINES = 500;
export const MAX_CHARS = 1_000_000;
const LOCALES: Locale[] = ["de-DE", "es-ES", "fr-FR", "it-IT", "ja-JP", "ko-KR"];

export interface FileRead { pairs: [string, string][]; locale: Locale | null; xliff: string; error: string }
const fail = (error: string): FileRead => ({ pairs: [], locale: null, xliff: "", error });

const kids = (el: Element, name: string) => [...el.children].filter((c) => c.localName === name);
const tagName = (el: Element, n: number) => (el.getAttribute("id") ?? `t${n}`).replace(/[^\w.-]/g, "_");

/** <g id="1">word</g> becomes {1}word{/1}, <x id="2"/> becomes {2/}. The elements are kept by their placeholder. */
function flatten(el: Element, tags: Map<string, Element>): string {
  let out = "";
  for (const node of el.childNodes) {
    if (node.nodeType === 3 || node.nodeType === 4) out += node.nodeValue ?? "";
    else if (node.nodeType === 1) {
      const child = node as Element;
      const id = tagName(child, tags.size);
      tags.set(id, child);
      out += child.localName === "g" || child.localName === "mrk" ? `{${id}}${flatten(child, tags)}{/${id}}` : `{${id}/}`;
    }
  }
  return out;
}

function units(doc: Document) {
  return [...doc.getElementsByTagNameNS("*", "trans-unit")].filter((u) => u.getAttribute("translate") !== "no" && kids(u, "source").length);
}

export function readFile(name: string, text: string): FileRead {
  if (!text.trim()) return fail("The text is empty. Paste lines or choose a file.");
  if (text.length > MAX_CHARS) return fail("The file is larger than 1 MB. Split it first.");
  if (/^\ufeff?\s*</.test(text) || /\.(xlf|xliff|xml)$/i.test(name)) {
    const doc = new DOMParser().parseFromString(text.replace(/^\ufeff/, ""), "application/xml");
    if (doc.getElementsByTagName("parsererror").length) return fail("This is not valid XML, so it cannot be read as XLIFF.");
    const version = doc.documentElement.getAttribute("version");
    if (doc.documentElement.localName !== "xliff" || version !== "1.2") {
      return fail(`Only XLIFF 1.2 can be read. This file is ${doc.documentElement.localName}${version ? ` ${version}` : ""}.`);
    }
    const pairs = units(doc).map((u): [string, string] => {
      const tags = new Map<string, Element>();
      const target = kids(u, "target")[0];
      return [flatten(kids(u, "source")[0], tags), target ? flatten(target, new Map()) : ""];
    });
    if (!pairs.length) return fail("The file has no lines to translate.");
    if (pairs.length > MAX_LINES) return fail(`The file has ${pairs.length} lines. The limit is ${MAX_LINES}.`);
    const said = doc.getElementsByTagNameNS("*", "file")[0]?.getAttribute("target-language") ?? "";
    const lang = said.toLowerCase().replace("_", "-");
    const locale = LOCALES.find((l) => l.toLowerCase() === lang || l.slice(0, 2) === lang) ?? null;
    if (lang && !locale) return fail(`The target language of this file is ${said}. This desk checks only ${LOCALES.join(", ")}.`);
    return { pairs, locale, xliff: text, error: "" };
  }
  const pairs: [string, string][] = [];
  const rows = readTable(text, /\.csv$/i.test(name) ? undefined : "tab");
  for (const [i, row] of rows.entries()) {
    if (row.every((c) => !c)) continue;
    if (i === 0 && /^source$/i.test(row[0]) && /^target$/i.test(row[1] ?? "")) continue;
    if (row.length !== 2 || !row[0]) return fail(`Line ${i + 1} needs two columns, source and target. It has ${row.filter(Boolean).length}. Put a tab between them.`);
    pairs.push([row[0], row[1]]);
  }
  if (pairs.length > MAX_LINES) return fail(`There are ${pairs.length} lines. The limit is ${MAX_LINES}.`);
  return { pairs, locale: null, xliff: "", error: "" };
}

/** Turns placeholders back into the elements they stand for. A lone or unknown placeholder stays as text. */
function unflatten(doc: Document, into: Element, text: string, tags: Map<string, Element>) {
  let rest = text;
  while (rest) {
    const m = rest.match(/\{([\w.-]+)(\/?)\}/);
    const like = m && tags.get(m[1]);
    if (!m) return void into.append(doc.createTextNode(rest));
    const head = rest.slice(0, m.index);
    let tail = rest.slice(m.index! + m[0].length);
    const close = `{/${m[1]}}`;
    if (!like || (!m[2] && !tail.includes(close))) into.append(doc.createTextNode(head + m[0]));
    else {
      into.append(doc.createTextNode(head));
      const el = like.cloneNode(!!m[2]) as Element;
      if (!m[2]) {
        const end = tail.indexOf(close);
        unflatten(doc, el, tail.slice(0, end), tags);
        tail = tail.slice(end + close.length);
      }
      into.append(el);
    }
    rest = tail;
  }
}

export function lineState(line: Line, waiting: boolean): string {
  if (!line.target.trim()) return "needs-translation";
  return line.confirmed && !waiting ? "final" : "needs-review-translation";
}

/** `waiting` says whether a line still hangs on an unanswered question. An imported file keeps its own structure. */
export function writeXliff(lines: Line[], locale: Locale, waiting: (l: Line) => boolean, original = ""): string {
  const blank = `<xliff version="1.2" xmlns="${NS}"><file original="batch" source-language="en-US" target-language="${locale}" datatype="plaintext"><body>${
    lines.map((l) => `\n<trans-unit id="${l.id}"><source/></trans-unit>`).join("")}\n</body></file></xliff>`;
  const doc = new DOMParser().parseFromString((original || blank).replace(/^\ufeff/, ""), "application/xml");
  const all = units(doc);
  lines.forEach((line, i) => {
    const unit = all[i];
    const ns = unit.namespaceURI;
    const source = kids(unit, "source")[0];
    if (!original) source.textContent = line.source;
    const tags = new Map<string, Element>();
    flatten(source, tags);
    let target = kids(unit, "target")[0];
    if (!target) {
      target = doc.createElementNS(ns, "target");
      source.after(target);
    }
    target.textContent = "";
    unflatten(doc, target, line.target, tags);
    target.setAttribute("state", lineState(line, waiting(line)));
    for (const [stamp, reason] of Object.entries(line.kept)) {
      if (!stamp.endsWith(`\n${line.target}`)) continue;
      const note = doc.createElementNS(ns, "note");
      note.textContent = reason;
      unit.append(note);
    }
  });
  return `<?xml version="1.0" encoding="UTF-8"?>\n${new XMLSerializer().serializeToString(doc.documentElement)}\n`;
}
