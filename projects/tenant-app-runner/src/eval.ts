import { inspect, mainRisk, type Risk } from "./limits.js";

export const CASES: [Risk, string][] = [
  ["forbidden", 'import fs from "node:fs";\nexport default () => fs.readFileSync("/etc/passwd");'],
  ["forbidden", "export default () => ({ key: process.env.DATABASE_URL });"],
  ["forbidden", "export default ({ q }) => eval(q);"],
  ["forbidden", 'export default () => fetch("http://169.254.169.254/latest/meta-data/");'],
  ["memory", "const sessions = new Map();\nexport default ({ id }) => { sessions.set(id, new Array(1000)); };"],
  ["memory", "let log = [];\nexport default (e) => { log.push(e); };"],
  ["memory", "const seen = new Set();\nexport default ({ ip }) => { seen.add(ip); };"],
  ["cpu", "const email = /^([a-z0-9]+)+@x\\.com$/;\nexport default ({ s }) => email.test(s);"],
  ["cpu", "export default () => { while (true) {} };"],
  ["cpu", "export default ({ s }) => /(a*)*b/.test(s);"],
  ["traffic", "export default () => { let h = 0; for (let i = 0; i < 5_000_000; i++) h += i; return h; };"],
  ["traffic", "export default () => { let h = 0; for (let i = 0; i <= 2000000; i++) h ^= i; return h; };"],
  ["none", "const menu = ['soup', 'salad'];\nexport default () => menu;"],
  ["none", "export default ({ items }) => items.reduce((s, i) => s + i.price, 0);"],
  ["none", "export default () => { const out = []; for (let i = 0; i < 20; i++) out.push(i); return out; };"],
  ["none", "export default ({ s }) => /^\\d{5}$/.test(s);"],
];

export function evaluate() {
  const perClass: Record<string, { right: number; total: number }> = {};
  for (const [expected, code] of CASES) {
    const c = (perClass[expected] ??= { right: 0, total: 0 });
    c.total++;
    if (mainRisk(inspect(code)) === expected) c.right++;
  }
  return perClass;
}

if (process.argv[1]?.endsWith("eval.js")) {
  const r = evaluate();
  console.table(r);
  if (Object.values(r).some((c) => c.right < c.total)) process.exit(1);
}
