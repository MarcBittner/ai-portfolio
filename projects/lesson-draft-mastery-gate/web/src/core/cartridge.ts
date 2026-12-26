import { strFromU8, strToU8, unzipSync, zipSync } from "fflate";
import type { Report } from "./check";
import { type Block, type Credit, type Doc, LETTERS, LINK, objectiveOf, PICTURE, base } from "./parse";

// XML 1.0 has no way to carry these characters, not even escaped.
const CONTROL = /[\u0000-\u0008\u000b\u000c\u000e-\u001f\ufffe\uffff]|[\ud800-\udbff](?![\udc00-\udfff])|(?<![\ud800-\udbff])[\udc00-\udfff]/g;
const esc = (s: string) => s.replace(CONTROL, "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const safeUrl = (u: string) => /^https?:\/\//i.test(u);

function inline(raw: string, held: Set<string>): string {
  const kept: string[] = [];
  const keep = (html: string) => `\u0001${kept.push(html) - 1}\u0001`;
  const s = raw.replaceAll("\u0001", "")
    .replace(PICTURE, (_, alt, path) => keep(`<img src="${held.has(base(path)) || !safeUrl(path) ? `../media/${esc(encodeURIComponent(base(path)))}` : esc(path)}" alt="${esc(alt)}" />`))
    .replace(LINK, (m, label, url) => (safeUrl(url) ? keep(`<a href="${esc(url)}">${esc(label)}</a>`) : esc(label) && m.replace(m, label)));
  return s.split(/(\u0001\d+\u0001)/).map((p) => (p.startsWith("\u0001") ? kept[Number(p.slice(1, -1))] : esc(p).replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>").replace(/(^|\s)\*([^*\s][^*]*)\*/g, "$1<em>$2</em>"))).join("");
}

export function creditLine(c: Credit): string {
  return [`${c.title || c.file}${c.creator ? `, by ${c.creator}` : ""}`, c.source, c.licence, c.changed ? "changed" : ""].filter(Boolean).join(". ");
}

function rows(blocks: Block[], held: Set<string>): string {
  const cells = blocks.map((b) => b.raw.replace(/^\||\|$/g, "").split("|").map((c) => c.trim()));
  const body = cells.filter((r) => !r.every((c) => /^:?-+:?$/.test(c)));
  return `<table>${body.map((r, i) => `<tr>${r.map((c) => (i ? `<td>${inline(c, held)}</td>` : `<th scope="col">${inline(c, held)}</th>`)).join("")}</tr>`).join("")}</table>`;
}

export function lessonHtml(doc: Doc, held: Set<string>): string {
  const out: string[] = [];
  for (let i = 0; i < doc.lesson.length; i++) {
    const b = doc.lesson[i];
    if (b.kind === "heading") out.push(`<h${Math.min(6, Math.max(2, b.level - 1))}>${inline(b.raw, held)}</h${Math.min(6, Math.max(2, b.level - 1))}>`);
    else if (b.kind === "para") out.push(`<p>${inline(b.raw, held)}</p>`);
    else if (b.kind === "quote") out.push(`<blockquote><p>${inline(b.raw, held)}</p></blockquote>`);
    else {
      const run = [b];
      while (doc.lesson[i + 1]?.kind === b.kind) run.push(doc.lesson[++i]);
      out.push(b.kind === "row" ? rows(run, held) : `<ul>${run.map((x) => `<li>${inline(x.raw, held)}</li>`).join("")}</ul>`);
    }
  }
  const used = doc.credits.filter((c) => doc.pictures.some((p) => p.file.toLowerCase() === c.file.toLowerCase()));
  if (used.length) out.push(`<h2>Picture credits</h2><ul>${used.map((c) => `<li>${esc(creditLine(c))}</li>`).join("")}</ul>`);
  const goals = doc.objectives.map((o) => `<li>${esc(o.text)}</li>`).join("");
  return `<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8" /><title>${esc(doc.title)}</title></head><body>\n<h1>${esc(doc.title)}</h1>\n` +
    `<h2>What you will learn</h2><ol>${goals}</ol>\n${out.join("\n")}\n</body></html>\n`;
}

const field = (k: string, v: string) => `<qtimetadatafield><fieldlabel>${k}</fieldlabel><fieldentry>${esc(v)}</fieldentry></qtimetadatafield>`;
const words = (s: string) => `<material><mattext texttype="text/plain">${esc(s)}</mattext></material>`;

function quizXml(r: Report): string {
  const items = r.doc.questions.map((q) => {
    const id = `q${q.n}`;
    const goal = objectiveOf(r.doc, q);
    const labels = q.options.map((o, i) => `<response_label ident="${id}_${LETTERS[i].toLowerCase()}">${words(o)}</response_label>`).join("");
    const tell = q.why ? `<respcondition continue="Yes"><conditionvar><other/></conditionvar><displayfeedback feedbacktype="Response" linkrefid="${id}_why"/></respcondition>` : "";
    return `<item ident="${id}" title="Question ${q.n}${goal ? `, objective ${goal.n}` : ""}"><itemmetadata><qtimetadata>${field("cc_profile", "cc.multiple_choice.v0p1")}</qtimetadata></itemmetadata>` +
      `<presentation>${words(q.stem)}<response_lid ident="${id}_response" rcardinality="Single"><render_choice>${labels}</render_choice></response_lid></presentation>` +
      `<resprocessing><outcomes><decvar maxvalue="100" minvalue="0" varname="SCORE" vartype="Decimal"/></outcomes>${tell}` +
      `<respcondition continue="No"><conditionvar><varequal respident="${id}_response">${id}_${LETTERS[q.answer].toLowerCase()}</varequal></conditionvar><setvar action="Set" varname="SCORE">100</setvar></respcondition></resprocessing>` +
      (q.why ? `<itemfeedback ident="${id}_why">${words(q.why)}</itemfeedback>` : "") + `</item>`;
  });
  return `<?xml version="1.0" encoding="UTF-8"?>\n<questestinterop xmlns="http://www.imsglobal.org/xsd/ims_qtiasiv1p2"><assessment ident="mastery_check" title="${esc(`Mastery check: ${r.doc.title}`)}">` +
    `<qtimetadata>${field("cc_profile", "cc.exam.v0p1")}${field("qmd_assessmenttype", "Examination")}${field("qmd_scoretype", "Percentage")}${field("cc_maxattempts", String(r.settings.tries))}</qtimetadata>` +
    `<section ident="root_section">\n${items.join("\n")}\n</section></assessment></questestinterop>\n`;
}

/** A Common Cartridge 1.1 package: one lesson page, its pictures and the mastery check. */
export function buildCartridge(r: Report, files: Map<string, Uint8Array>): Uint8Array {
  if (r.stops.length) throw new Error(`The draft is held: ${r.stops[0].title}`);
  const { doc } = r;
  const pics = [...new Set(doc.pictures.map((p) => p.file))].filter((f) => files.has(f));
  const title = (tag: string) => `<${tag}>${esc(doc.title)}</${tag}>`;
  const manifest = `<?xml version="1.0" encoding="UTF-8"?>\n<manifest identifier="lesson_package" xmlns="http://www.imsglobal.org/xsd/imsccv1p1/imscp_v1p1" xmlns:lomimscc="http://ltsc.ieee.org/xsd/imsccv1p1/LOM/manifest">` +
    `<metadata><schema>IMS Common Cartridge</schema><schemaversion>1.1.0</schemaversion><lomimscc:lom><lomimscc:general><lomimscc:title><lomimscc:string language="en-US">${esc(doc.title)}</lomimscc:string></lomimscc:title></lomimscc:general></lomimscc:lom></metadata>` +
    `<organizations><organization identifier="org_1" structure="rooted-hierarchy"><item identifier="root"><item identifier="module_1">${title("title")}` +
    `<item identifier="item_lesson" identifierref="res_lesson"><title>Lesson</title></item><item identifier="item_check" identifierref="res_check"><title>Mastery check</title></item></item></item></organization></organizations>` +
    `<resources><resource identifier="res_lesson" type="webcontent" href="lesson/lesson.html"><file href="lesson/lesson.html"/>${pics.map((_, i) => `<dependency identifierref="res_pic_${i + 1}"/>`).join("")}</resource>` +
    `<resource identifier="res_check" type="imsqti_xmlv1p2/imscc_xmlv1p1/assessment"><file href="mastery-check/assessment.xml"/></resource>` +
    pics.map((f, i) => `<resource identifier="res_pic_${i + 1}" type="webcontent" href="media/${esc(f)}"><file href="media/${esc(f)}"/></resource>`).join("") + `</resources></manifest>\n`;
  return zipSync({
    "imsmanifest.xml": strToU8(manifest),
    "lesson/lesson.html": strToU8(lessonHtml(doc, new Set(pics))),
    "mastery-check/assessment.xml": strToU8(quizXml(r)),
    ...Object.fromEntries(pics.map((f) => [`media/${f}`, files.get(f)!])),
  });
}

export interface ReadBack { questions: number; keys: number; files: number; faults: string[] }

/** Opens the finished package as another program would and compares it with the draft. */
export function readBack(zip: Uint8Array, r: Report): ReadBack {
  const entries = unzipSync(zip);
  const xml = (name: string) => new DOMParser().parseFromString(strFromU8(entries[name] ?? new Uint8Array()), "application/xml");
  const faults: string[] = [];
  const manifest = xml("imsmanifest.xml");
  const quiz = xml("mastery-check/assessment.xml");
  if (manifest.querySelector("parsererror") || quiz.querySelector("parsererror")) return { questions: 0, keys: 0, files: 0, faults: ["The package holds a file that is not valid XML"] };
  const listed = [...manifest.getElementsByTagName("file")].map((f) => f.getAttribute("href") ?? "");
  for (const f of listed) if (!entries[f]) faults.push(`${f} is listed but not in the package`);
  const items = [...quiz.getElementsByTagName("item")];
  let keys = 0;
  r.doc.questions.forEach((q, i) => {
    const item = items[i];
    const said = item?.getElementsByTagName("varequal")[0]?.textContent ?? "";
    const label = [...(item?.getElementsByTagName("response_label") ?? [])].find((l) => l.getAttribute("ident") === said);
    if (label?.textContent === q.options[q.answer].replace(CONTROL, "")) keys++;
    else faults.push(`Question ${q.n} has a different key in the package`);
  });
  const held = new Set(Object.keys(entries).filter((n) => n.startsWith("media/")).map((n) => n.slice(6)));
  for (const p of new Set(r.doc.pictures.filter((x) => !held.has(x.file) && !safeUrl(x.path)).map((x) => x.file))) faults.push(`${p} is not in the package. Upload it to the course files.`);
  return { questions: items.length, keys, files: listed.length, faults };
}
