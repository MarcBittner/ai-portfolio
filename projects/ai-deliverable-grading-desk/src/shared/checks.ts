import { evaluate, parseCell } from "./sheet.js";
import type { Finding, Task } from "./types.js";

const close = (a: number, b: number) => Math.abs(a - b) < 0.05;
const numbers = (text: string) => (text.match(/\d[\d,]*(\.\d+)?/g) ?? []).map((n) => Number(n.replace(/,/g, "")));
const words = (text: string) => text.split(/\s+/).filter(Boolean).length;

export function runChecks(task: Task): Finding[] {
  const found: Omit<Finding, "id">[] = [];
  const add = (criterion: Finding["criterion"], severity: Finding["severity"], where: string, message: string) =>
    found.push({ criterion, severity, where, message });
  const { artifact, requirements: req } = task;

  if (artifact.kind === "spreadsheet") {
    for (const [name, expected] of Object.entries(req.cells ?? {})) {
      const [r, c] = parseCell(name)!;
      const raw = artifact.rows[r]?.[c];
      if (raw === undefined || raw === "") {
        add("usability", "major", name, `${name} is empty. The source gives ${expected}.`);
        continue;
      }
      if (typeof raw !== "string" || !raw.startsWith("=")) {
        add("usability", "minor", name, `${name} is a typed number. It will not update when the data changes.`);
      }
      try {
        const got = typeof raw === "number" ? raw : evaluate(artifact.rows, raw);
        if (!close(got, expected)) {
          add("accuracy", "major", name, `${name} shows ${Math.round(got * 10) / 10}. The source data gives ${expected}.`);
        }
      } catch (e) {
        add("accuracy", "major", name, `${name} does not calculate: ${(e as Error).message}.`);
      }
    }
  } else {
    const parts =
      artifact.kind === "document"
        ? artifact.blocks.map((b) => ({ id: b.id, title: b.heading ?? "", text: b.text }))
        : artifact.slides.map((s) => ({ id: s.id, title: s.title, text: s.bullets.join(" ") }));
    const known = new Set(numbers([task.request, ...task.source.rows.flat()].join(" ")));
    for (const part of parts) {
      for (const n of new Set(numbers(`${part.title} ${part.text}`))) {
        if (!known.has(n)) add("accuracy", "major", part.id, `The figure ${n} is not in the source or the request.`);
      }
    }
    for (const section of req.sections ?? []) {
      if (!parts.some((p) => p.title.toLowerCase().includes(section.toLowerCase()))) {
        add("quality", "major", "whole answer", `The requested "${section}" section is missing.`);
      }
    }
    if (req.maxWords) {
      const count = parts.reduce((t, p) => t + words(p.text), 0);
      if (count > req.maxWords) add("usability", "minor", "whole answer", `${count} words; the limit was ${req.maxWords}.`);
    }
    if (artifact.kind === "slides" && req.maxBullets) {
      for (const s of artifact.slides) {
        if (s.bullets.length > req.maxBullets) {
          add("usability", "minor", s.id, `${s.bullets.length} bullets; the limit was ${req.maxBullets} a slide.`);
        }
      }
    }
  }
  return found.map((f, i) => ({ id: `check-${i + 1}`, ...f }));
}

export function places(task: Task): string[] {
  const a = task.artifact;
  if (a.kind === "document") return ["whole answer", ...a.blocks.map((b) => b.id)];
  if (a.kind === "slides") return ["whole answer", ...a.slides.map((s) => s.id)];
  return ["whole answer", ...a.rows.flatMap((r, y) => r.map((_, x) => `${String.fromCharCode(65 + x)}${y + 1}`))];
}
