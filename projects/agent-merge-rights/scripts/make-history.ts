/** Makes the invented merge history of the sample. The same seed always gives the same file. */
import { readdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const root = join(import.meta.dirname, "../sample");
const SEED = 20_261_223;
const COUNT = 200;

let state = SEED;
function random(): number {
  state = (Math.imul(state ^ (state >>> 15), 0x2c1b3c6d) + 0x9e3779b9) | 0;
  let mixed = Math.imul(state ^ (state >>> 12), 0x297a2d39);
  mixed ^= mixed >>> 15;
  return (mixed >>> 0) / 2 ** 32;
}
const pick = <T>(items: readonly T[]): T => items[Math.floor(random() * items.length)]!;
function weighted<T extends string>(weights: Record<T, number>): T {
  let left = random() * (Object.values(weights) as number[]).reduce((sum, weight) => sum + weight, 0);
  for (const [name, weight] of Object.entries(weights) as [T, number][]) if ((left -= weight) < 0) return name;
  return Object.keys(weights)[0] as T;
}

const PARTS = { "call-transfer": 23, "hold-queue": 18, metrics: 14, reports: 15, webhooks: 8, "caller-verification": 8, "payment-capture": 11 };
const OTHER = { "package.json": 6, ".gitlab-ci.yml": 4, "charts/phone-agent/values.yaml": 5, "README.md": 3 };
const PEOPLE = ["dev-01", "dev-02", "dev-03", "dev-04", "dev-05", "dev-06", "dev-07", "dev-08", "dev-09"];
const VERBS = ["Adjust", "Fix", "Extend", "Simplify", "Clean up", "Rework"];

const requests = Array.from({ length: COUNT }, (_, index) => {
  const files = new Set<string>();
  const parts = new Set<string>();
  const howMany = random() < 0.2 ? 2 : 1;
  if (random() < 0.09) files.add(weighted(OTHER));
  else {
    while (parts.size < howMany) parts.add(weighted(PARTS));
    for (const part of parts) {
      const all = readdirSync(join(root, "src", part)).sort();
      const source = pick(all.filter((name) => !name.includes(".test.")));
      files.add(`src/${part}/${source}`);
      if (random() < 0.6) files.add(`src/${part}/${source.replace(".ts", ".test.ts")}`);
    }
    if (random() < 0.07) files.add(weighted(OTHER));
  }
  const about = parts.size > 0 ? [...parts].join(" and ").replaceAll("-", " ") : "project files";
  return { id: `!${1001 + index}`, title: `${pick(VERBS)} ${about}`, author: random() < 0.1 ? "coding-agent" : pick(PEOPLE), files: [...files].sort() };
});

const note = `Invented. Made by scripts/make-history.ts with seed ${SEED}. No real team worked like this.`;
writeFileSync(join(root, "history.json"), `${JSON.stringify({ note, requests }, null, 1)}\n`);
console.log(`${requests.length} requests, ${requests.filter((request) => request.author === "coding-agent").length} by the agent`);
