import { createClient } from "@supabase/supabase-js";

const url = process.env.SUPABASE_URL, anon = process.env.SUPABASE_ANON_KEY, svc = process.env.SUPABASE_SERVICE_KEY;
const opts = { auth: { persistSession: false, autoRefreshToken: false } };
let fails = 0;
const check = (name, ok, extra = "") => { console.log(`${ok ? "PASS" : "FAIL"} ${name}${extra ? " :: " + extra : ""}`); if (!ok) fails++; };

async function visitor() {
  const c = createClient(url, anon, opts);
  const { data, error } = await c.auth.signInAnonymously();
  if (error) throw new Error(error.message);
  const now = Date.now();
  const v = await c.from("visitors").insert({ id: data.user.id, created_at: now, seen_at: now });
  if (v.error) throw new Error("visitor row: " + v.error.message);
  return { c, id: data.user.id, token: data.session.access_token };
}

async function rest(token, path, init = {}) {
  const r = await fetch(`${url}/rest/v1/${path}`, { ...init, headers: { apikey: anon, authorization: `Bearer ${token}`, "content-type": "application/json", prefer: "return=representation", ...(init.headers ?? {}) } });
  const text = await r.text();
  let body; try { body = JSON.parse(text); } catch { body = text; }
  return { status: r.status, body };
}

const entry = (who) => ({ t: "00:00:00", pair: ["x", "y"], verdict: "merge", who, proposal: "unsure", proposal_label: "test", overrode_proposal: false });
const A = await visitor(), B = await visitor();
const svcc = createClient(url, svc, opts);

for (const [v, d] of [[A, "sports"], [B, "sports"], [B, "customer"]]) {
  const r = await v.c.rpc("rs_decide", { p_dataset: d, p_a: "iso-a", p_b: "iso-b", p_verdict: "merge", p_entry: entry(v.id) });
  check(`${v.id.slice(0, 4)} records a decision in ${d}`, !r.error, r.error?.message);
  await v.c.rpc("rs_propose", { p_dataset: d, p_a: "iso-a", p_b: "iso-b", p_proposal: { verdict: "unsure", fields: [], reason: "x", tier: "offline", label: "x" } });
}

for (const t of ["decisions", "proposals", "audit", "visitors"]) {
  const col = t === "visitors" ? "id" : "visitor";
  const r = await rest(A.token, `${t}?${col}=eq.${B.id}`);
  check(`A reads 0 of B's rows in ${t}`, r.status === 200 && Array.isArray(r.body) && r.body.length === 0, `status ${r.status}`);
  const all = await rest(A.token, `${t}?select=${col}`);
  check(`A's unfiltered ${t} read holds only A's rows`, all.status === 200 && all.body.length > 0 && all.body.every((x) => x[col] === A.id), `rows ${all.body.length}`);
}

const state = await A.c.rpc("rs_state", { p_dataset: "sports" });
check("rs_state returns only A's rows", !state.error && state.data.decisions.length === 1 && state.data.audit.length === 1 && state.data.audit[0].who === A.id);

const up = await rest(A.token, `decisions?visitor=eq.${B.id}`, { method: "PATCH", body: JSON.stringify({ verdict: "no_merge" }) });
check("A cannot update B's decision", up.status === 200 && up.body.length === 0, `status ${up.status}`);
const del = await rest(A.token, `audit?visitor=eq.${B.id}`, { method: "DELETE" });
check("A cannot delete B's audit entries", del.status === 200 && del.body.length === 0, `status ${del.status}`);
const forge = await rest(A.token, "decisions", { method: "POST", body: JSON.stringify({ visitor: B.id, dataset: "sports", a: "f", b: "g", verdict: "merge" }) });
check("A cannot write a decision as B", forge.status >= 400, `status ${forge.status}`);
const stale = await rest(A.token, `proposals?visitor=eq.${B.id}`, { method: "DELETE" });
check("A cannot delete B's proposals", stale.status === 200 && stale.body.length === 0);

const rec = await rest(A.token, "records?select=id&limit=1");
check("A can read the records", rec.status === 200 && rec.body.length === 1, `status ${rec.status}`);
const wr = await rest(A.token, "records", { method: "POST", body: JSON.stringify({ dataset: "sports", ord: 999, id: "forged", source: "portal", raw: {} }) });
check("A cannot write a record", wr.status >= 400, `status ${wr.status}`);
const key = await rest(A.token, "truth_key?select=id&limit=1");
check("A cannot read the answer key", key.status >= 400 || (Array.isArray(key.body) && key.body.length === 0), `status ${key.status}`);
const none = await rest(anon, "records?select=id&limit=1");
check("a caller with no sign-in cannot read records", none.status >= 400 || (Array.isArray(none.body) && none.body.length === 0), `status ${none.status}`);
const full = await svcc.from("truth_key").select("id", { count: "exact", head: true });
check("the server key can read the answer key", !full.error && (full.count ?? 0) > 0);

await A.c.rpc("rs_reset", { p_dataset: "sports" });
const left = await svcc.from("decisions").select("visitor, dataset").eq("visitor", B.id);
check("A's reset leaves B's rows alone", left.data?.length === 2);
const gone = await svcc.from("decisions").select("visitor").eq("visitor", A.id);
check("A's reset clears A's own", gone.data?.length === 0);
const bres = await B.c.rpc("rs_reset", { p_dataset: "customer" });
const bs = await svcc.from("decisions").select("dataset").eq("visitor", B.id);
check("a reset clears only the data set asked for", !bres.error && bs.data?.length === 1 && bs.data[0].dataset === "sports");

for (const id of [A.id, B.id]) await svcc.auth.admin.deleteUser(id);
console.log(fails ? `${fails} FAILED` : "all passed");
process.exit(fails ? 1 : 0);
