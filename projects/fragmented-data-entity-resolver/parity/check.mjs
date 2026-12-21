// Compares a running server with parity/golden.json. Usage: BASE_URL=http://host:port node parity/check.mjs
// OFFLINE_PROPOSER=1 also checks the rule-based proposer (server started with no model key).
import { readFileSync } from "node:fs";
import { isDeepStrictEqual } from "node:util";

const base = process.env.BASE_URL ?? "http://127.0.0.1:3000";
const golden = JSON.parse(readFileSync(new URL("./golden.json", import.meta.url)));
let cookie = "";
let bad = 0;

async function call(path, body) {
  const r = await fetch(base + path, {
    method: body ? "POST" : "GET",
    headers: { "content-type": "application/json", ...(cookie && { cookie }) },
    body: body && JSON.stringify(body),
  });
  for (const c of r.headers.getSetCookie()) cookie = c.split(";")[0];
  if (!r.ok) throw new Error(`${path} answered ${r.status}`);
  return r.json();
}

function same(name, got, want) {
  const ok = isDeepStrictEqual(got, want);
  if (!ok) bad++;
  console.log(ok ? "ok  " : "DIFF", name);
}

try {
  const page = await fetch(base + "/", { redirect: "manual" });
  if (!(await page.text()).includes("/_next/")) throw new Error("home page is not served by Next.js");
  for (const [d, want] of Object.entries(golden)) {
    for (const k of ["records", "run", "entities", "queue", "eval", "transfers"]) {
      if (!want[k]) continue;
      const got = await call(k === "transfers" ? "/api/transfers" : `/api/${k}?d=${d}`);
      same(`${d} ${k}`, d === "customer" && k === "records" ? got.map((r) => r.raw) : got, want[k]);
    }
    if (process.env.OFFLINE_PROPOSER) {
      for (const p of want.proposed_offline) {
        const got = await call(`/api/propose?d=${d}`, { a: p.a.id ?? p.a, b: p.b.id ?? p.b });
        same(`${d} proposal`, got, p);
      }
    }
  }
} catch (e) {
  console.log("FAIL", e.message);
  bad++;
}
console.log(bad ? `parity: ${bad} problem(s)` : "parity: all equal");
process.exit(bad ? 1 : 0);
