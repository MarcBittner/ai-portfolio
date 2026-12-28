import { createClient } from "@supabase/supabase-js";

const url = process.env.SUPABASE_URL, anon = process.env.SUPABASE_ANON_KEY, svc = process.env.SUPABASE_SERVICE_KEY;
const opts = { auth: { persistSession: false, autoRefreshToken: false } };
let fails = 0;
const check = (name, ok, extra = "") => { console.log(`${ok ? "PASS" : "FAIL"} ${name}${extra ? " :: " + extra : ""}`); if (!ok) fails++; };

async function visitor() {
  const c = createClient(url, anon, opts);
  const { data, error } = await c.auth.signInAnonymously();
  if (error) throw new Error(error.message);
  const id = data.user.id;
  const now = Date.now();
  const v = await c.from("visitors").insert({ id, day: 1, created_at: now, seen_at: now });
  if (v.error) throw new Error("visitor row: " + v.error.message);
  return { c, id, token: data.session.access_token };
}

async function rest(token, path, init = {}) {
  const r = await fetch(`${url}/rest/v1/${path}`, { ...init, headers: { apikey: anon, authorization: `Bearer ${token}`, "content-type": "application/json", prefer: "return=representation", ...(init.headers ?? {}) } });
  const text = await r.text();
  let body; try { body = JSON.parse(text); } catch { body = text; }
  return { status: r.status, body };
}

const A = await visitor(), B = await visitor();
const svcc = createClient(url, svc, opts);

await A.c.from("lists").insert({ name: "A list", filters: { sport: "Football" }, seen_ids: [], seen_day: 1 });
await A.c.from("notes").insert({ athlete_id: "a0007", note: "A note" });
await A.c.from("follows").insert({ kind: "team", ref: "s2" });
await A.c.from("vstate").insert({ key: "board", data: { items: [{ id: "A" }] } });
await A.c.from("vlog").insert({ day: 1, actor: "You", kind: "board", text: "A line" });
await A.c.from("decisions").insert({ record_id: "r-isolation-a", verdict: "no_match" });
const bl = await B.c.from("lists").insert({ name: "B list", filters: { sport: "Football" }, seen_ids: [], seen_day: 1 }).select().single();
check("B can create own list", !bl.error, bl.error?.message);
await B.c.from("notes").insert({ athlete_id: "a0005", status: "offered", note: "B private note" });
await B.c.from("vstate").insert({ key: "board", data: { items: [{ id: "B" }] } });
await B.c.from("vlog").insert({ day: 1, actor: "You", kind: "board", text: "B private line" });
await B.c.from("follows").insert({ kind: "team", ref: "s1" });
await B.c.from("decisions").insert({ record_id: "r-isolation-test", verdict: "no_match" });
await B.c.from("visitors").update({ day: 7 }).eq("id", B.id);

for (const t of ["lists", "notes", "follows", "decisions", "vstate", "vlog"]) {
  const r = await rest(A.token, `${t}?visitor=eq.${B.id}`);
  check(`A reads 0 of B's rows in ${t} (REST, A's token)`, r.status === 200 && Array.isArray(r.body) && r.body.length === 0, `status ${r.status} rows ${Array.isArray(r.body) ? r.body.length : r.body?.message}`);
  const all = await rest(A.token, `${t}?select=visitor`);
  check(`A's unfiltered ${t} read holds only A's rows`, all.status === 200 && all.body.length > 0 && all.body.every((x) => x.visitor === A.id), `rows ${all.body.length}`);
}
const vis = await rest(A.token, `visitors?id=eq.${B.id}`);
check("A reads 0 of B's visitor row", vis.status === 200 && vis.body.length === 0);

const up = await rest(A.token, `lists?id=eq.${bl.data.id}`, { method: "PATCH", body: JSON.stringify({ name: "hijack" }) });
check("A cannot update B's list", up.status === 200 && up.body.length === 0, `status ${up.status}`);
const del = await rest(A.token, `notes?visitor=eq.${B.id}`, { method: "DELETE" });
check("A cannot delete B's note", del.status === 200 && del.body.length === 0, `status ${del.status}`);
const forge = await rest(A.token, "notes", { method: "POST", body: JSON.stringify({ visitor: B.id, athlete_id: "a0006", note: "forged" }) });
check("A cannot write a row as B", forge.status >= 400, `status ${forge.status}`);
const sf = await rest(A.token, "vstate", { method: "POST", body: JSON.stringify({ visitor: B.id, key: "me", data: {} }) });
check("A cannot write B's private state", sf.status >= 400, `status ${sf.status}`);
const so = await rest(A.token, `vstate?visitor=eq.${B.id}`, { method: "PATCH", body: JSON.stringify({ data: { items: [] } }) });
check("A cannot change B's board", so.status === 200 && so.body.length === 0, `status ${so.status}`);
const dv = await rest(A.token, `visitors?id=eq.${B.id}`, { method: "PATCH", body: JSON.stringify({ day: 30 }) });
check("A cannot move B's day cursor", dv.status === 200 && dv.body.length === 0);

const still = await svcc.from("lists").select("name").eq("id", bl.data.id).single();
const bn = await svcc.from("notes").select("note").eq("visitor", B.id);
const bv = await svcc.from("visitors").select("day").eq("id", B.id).single();
check("B's rows are intact after A's attempts", still.data?.name === "B list" && bn.data?.length === 1 && bn.data[0].note === "B private note" && bv.data?.day === 7);

const cur = await A.c.rpc("tpi_cards", { p_day: 1, p_ids: ["a0005"] });
check("A reads shared athletes through rpc", !cur.error && cur.data.length === 1);
const aacc = await A.c.rpc("tpi_accuracy", { p_day: 40 });
const bd = await B.c.rpc("tpi_accuracy", { p_day: 40 });
check("scoring function returns totals only", !aacc.error && Object.keys(aacc.data).every((k) => typeof aacc.data[k] === "number") && "arrivals" in aacc.data);

for (const [who, token] of [["authenticated visitor", A.token], ["anonymous (no session)", anon]]) {
  const tk = await rest(token, "truth_key?limit=1");
  check(`${who} cannot read truth_key`, tk.status >= 400 || (Array.isArray(tk.body) && tk.body.length === 0), `status ${tk.status} ${JSON.stringify(tk.body).slice(0, 80)}`);
  const wr = await rest(token, "athletes", { method: "POST", body: JSON.stringify({ id: "a9999", first: "X", last: "Y" }) });
  check(`${who} cannot write athletes`, wr.status >= 400, `status ${wr.status}`);
  const up2 = await rest(token, "athletes?id=eq.a0005", { method: "PATCH", body: JSON.stringify({ first: "Hacked" }) });
  check(`${who} cannot update athletes`, up2.status >= 400 || (Array.isArray(up2.body) && up2.body.length === 0), `status ${up2.status}`);
  for (const t of ["r_players", "r_teams", "r_portal"]) {
    const w = await rest(token, `${t}?id=like.*1`, { method: "PATCH", body: JSON.stringify({ name: "Hacked" }) });
    check(`${who} cannot change ${t}`, w.status >= 400, `status ${w.status}`);
  }
  const rd = await rest(token, "athletes?limit=1");
  if (token === anon) check("anonymous (no session) cannot read athletes", rd.status >= 400 || (Array.isArray(rd.body) && rd.body.length === 0), `status ${rd.status}`);
}
const a = await rest(A.token, "athletes?id=eq.a0005&select=first");
check("athlete a0005 unchanged", a.body[0]?.first !== "Hacked");

for (const [name, token] of [["A", A.token], ["B", B.token]]) await svcc.auth.admin.deleteUser(name === "A" ? A.id : B.id);
const gone = await svcc.from("lists").select("id").eq("id", bl.data.id);
check("deleting the user removes the visitor's rows", gone.data.length === 0);
console.log(fails ? `FAILED ${fails}` : "ALL PASS");
process.exit(fails ? 1 : 0);
