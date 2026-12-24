import { useEffect, useState } from "react";
import * as api from "./api";
import { Email, StepValue, Who } from "./parts";
import type { Category, Decision, Expected, Outputs, Request, Route, Sample, Workspace } from "./types";
import { nextId, parseEarlier, parseTotal, STEP_NAMES, STEPS } from "./view";

const EXAMPLE = "Hello,\nplease order 30 cleaning pads for the floor machine in building 3.\nTotal $1,240.00 from Bluestem Office Co.\nThank you";

export default function TryRequest({ sample, work, save, open }: { sample: Sample; work: Workspace; save: (w: Workspace) => void; open: (id: string) => void }) {
  const [unit, setUnit] = useState("Facilities Branch");
  const [received, setReceived] = useState("2026-04-02");
  const [email, setEmail] = useState(EXAMPLE);
  const [earlier, setEarlier] = useState("");
  const [got, setGot] = useState<{ request: Request; steps: Outputs }>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [total, setTotal] = useState("");
  const [category, setCategory] = useState<Category | "">("");
  const [vendor, setVendor] = useState("");
  const [route, setRoute] = useState<Route>("card");
  const [title, setTitle] = useState("");
  const [rule, setRule] = useState<Decision>();
  const next = work.versions.at(-1)!.number + 1;

  const run = async () => {
    if (email.trim().length < 10) return setError("The email is too short. Paste at least 10 characters.");
    const orders = parseEarlier(earlier);
    if (orders.error) return setError(orders.error);
    setBusy(true);
    setError("");
    try {
      const r = await api.run(work.draft, { unit, received, email, earlier: orders.rows });
      setGot(r);
      setTotal(r.steps.read.total === null ? "" : String(r.steps.read.total));
      setCategory(r.steps.read.category ?? "");
      setVendor(r.steps.read.vendor ?? "");
      setTitle("");
    } catch (e) { setGot(undefined); setError((e as Error).message); } finally { setBusy(false); }
  };

  const amount = parseTotal(total);
  const facts = got && amount !== undefined ? { total: amount, category: category || null, vendor: vendor.trim() || null } : undefined;
  const key = JSON.stringify(facts);
  useEffect(() => {
    if (!facts || !got) { setRule(undefined); return; }
    let on = true;
    api.rightAnswer(got.request, { ...facts, route: "ask" }).then(
      (d) => { if (on) { setRule(d); setRoute(d.route); } },
      (e: Error) => { if (on) setError(e.message); });
    return () => { on = false; };
  }, [key, got]);

  // An answer from an older draft must not stand under the new draft's name.
  useEffect(() => setGot(undefined), [work.draft, next]);

  const full = work.cases.length >= 40;
  const keep = () => {
    if (!got || !facts) return;
    const expected: Expected = { ...facts, route };
    const id = nextId(work.cases);
    setTitle("");
    save({ ...work, cases: [...work.cases, { id, title: title.trim(), request: got.request, expected }] });
    open(id);
  };

  return (
    <div className="split">
      <section>
        <h1>Try a request on draft {next}</h1>
        <p>Paste any purchase request. {sample.model ? "The language model reads it and writes the reply. If it fails, the rule runner and the template answer." : "No model is connected, so the rule runner reads it and the template writes the reply."} Do not paste real data.</p>
        <label><span>Unit</span><input value={unit} maxLength={120} onChange={(e) => setUnit(e.target.value)} /></label>
        <label><span>Received</span><input type="date" value={received} onChange={(e) => setReceived(e.target.value)} /></label>
        <label><span>Email</span><textarea rows={9} maxLength={6000} value={email} onChange={(e) => setEmail(e.target.value)} /></label>
        <label><span>Earlier orders by this unit, one per line: date, vendor, amount</span>
          <textarea rows={2} value={earlier} placeholder="2026-03-20, Bluestem Office Co, 8900" onChange={(e) => setEarlier(e.target.value)} /></label>
        <button className="main" disabled={busy || !email.trim() || !unit.trim() || !received} onClick={run}>{busy ? "Running…" : `Run draft ${next}`}</button>
        {error && <p className="error" role="alert">{error}</p>}
      </section>
      {got ? <section className="trace">
        <h2>What draft {next} did</h2>
        <Email email={got.request.email} marks={got.steps.read.marks} />
        <ol className="steps">
          {STEPS.map((s) => (
            <li key={s}><h3>{STEP_NAMES[s]}</h3>
              {s === "read" && <Who source={got.steps.read.source!} {...got.steps.read} />}
              {s === "reply" && <Who {...got.steps.reply} />}
              <StepValue step={s} value={got.steps[s]} sample={sample} wrong={[]} />
            </li>))}
        </ol>
        <h2>Correct it and keep it as a test</h2>
        <div className="form">
          <label><span>Right total (empty if not stated)</span><input value={total} inputMode="decimal" onChange={(e) => setTotal(e.target.value)} /></label>
          <label><span>Right category</span><select value={category} onChange={(e) => setCategory(e.target.value as Category | "")}>
            <option value="">not clear</option><option>supplies</option><option>services</option><option>construction</option></select></label>
          <label><span>Right vendor (empty if not named)</span><input value={vendor} maxLength={120} onChange={(e) => setVendor(e.target.value)} /></label>
          <label><span>Right route</span><select value={route} onChange={(e) => setRoute(e.target.value as Route)}>
            {Object.entries(sample.routes).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
          <label><span>Name of the test</span><input value={title} maxLength={120} onChange={(e) => setTitle(e.target.value)} /></label>
        </div>
        {amount === undefined && <p className="bad">Write the total as a number, for example 1240.00.</p>}
        {rule && <p className={rule.route === route ? "ok" : "bad"}>The handbook gives: {sample.routes[rule.route]}. {rule.why}{rule.route !== route && " Your route differs. Save it only if you are sure."}</p>}
        {full && <p className="bad">The bench holds 40 tests. Remove one of yours first.</p>}
        <button className="main" disabled={!facts || !rule || !title.trim() || full} onClick={keep}>Save as a test</button>
        {!title.trim() && <small> Give the test a name first.</small>}
      </section> : <section className="empty"><p>The four steps appear here with what each one gave. You can then correct the answer and keep the request as a test.</p></section>}
    </div>
  );
}
