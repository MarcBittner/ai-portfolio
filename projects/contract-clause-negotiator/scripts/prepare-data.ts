// Rebuilds data/*.json.gz from CUAD v1 (CC BY 4.0). Usage: node --experimental-strip-types scripts/prepare-data.ts <unzipped-cuad-dir>
import { readFileSync, writeFileSync } from "node:fs";
import { gzipSync } from "node:zlib";
import { CATEGORIES } from "../src/categories.ts";
import { segment } from "../src/segment.ts";

const dir = process.argv[2];
const flat = (s: string) => s.replace(/\s+/g, " ").trim();
const escape = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

function load(file: string) {
  return JSON.parse(readFileSync(`${dir}/${file}`, "utf8")).data.map((doc: any) => {
    const { context, qas } = doc.paragraphs[0];
    const answers = (name: string): string[] =>
      qas.filter((q: any) => q.id.split("__").pop().replace(/_\d+$/, "") === name).flatMap((q: any) => q.answers.map((a: any) => flat(a.text)));
    const parties = answers("Parties").filter((p) => p.length > 3 && !/^(the )?(party|parties|company|distributor|supplier|customer|licensor|licensee|agent|seller|buyer|client|vendor|consultant)s?$/i.test(p)).sort((a, b) => b.length - a.length);
    const mask = (s: string) =>
      parties.reduce((t, p) => t.replace(new RegExp(`(?<![A-Za-z])${escape(p)}(?![A-Za-z])`, "gi"), "[PARTY]"), s)
        .replace(/[\w.+-]+@[\w-]+\.[\w.]+/g, "[EMAIL]").replace(/\+?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}/g, "[PHONE]");
    const spans = CATEGORIES.map((c) => answers(c.label));
    return segment(context).map((p) => {
      const labels = spans.flatMap((list, i) =>
        list.some((a) => p.includes(a) || (a.length > 60 && (p.includes(a.slice(0, 60)) || p.includes(a.slice(-60))))) ? [i] : []);
      return { t: mask(p), y: labels };
    });
  });
}

// deterministic sample so a rebuild is byte-stable
let seed = 7;
const rand = () => (seed = (seed * 48271) % 2147483647) / 2147483647;

const train = load("train_separate_questions.json").flatMap((d: any[], i: number) =>
  d.filter((p) => p.y.length > 0 || rand() < 0.12).map((p) => ({ ...p, d: i })));
const test = load("test.json").filter((_: unknown, i: number) => i % 2 === 0).map((d: any[]) => d);
writeFileSync("data/train.json.gz", gzipSync(JSON.stringify(train), { level: 9 }));
writeFileSync("data/test.json.gz", gzipSync(JSON.stringify(test), { level: 9 }));
console.log("train paragraphs", train.length, "positive", train.filter((p: any) => p.y.length).length, "test contracts", test.length, "test paragraphs", test.flat().length);
