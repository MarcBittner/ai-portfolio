import { useEffect, useRef, useState } from "react";
import { call, type Limits, type Offer, type Run, type Sample, type Understood } from "./api";
import { Checkout } from "./Checkout";
import { OfferDetail } from "./OfferDetail";
import { Request } from "./Request";
import { DECISION, MARK, money, nextId, outcome, whoPicked, withRequest } from "./view";

const BLANK = { waterproof: false, no_down: false, returns: false, rate: 7, duty: 20 };

export function App() {
  const [sample, setSample] = useState<Sample | null>(null);
  const [text, setText] = useState("");
  const [limits, setLimits] = useState<Limits | null>(null);
  const [offers, setOffers] = useState<Offer[]>([]);
  const [run, setRun] = useState<Run | null>(null);
  const [ran, setRan] = useState<Limits | null>(null);
  const [open, setOpen] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [own, setOwn] = useState("");
  const latest = useRef(0);

  const shop = async (l: Limits, list: Offer[], show?: string) => {
    const mine = ++latest.current;
    setBusy(true); setError("");
    try {
      const r = await call<Run>("run", { limits: l, offers: list.map(({ id, name, text }) => ({ id, name, text })) });
      if (mine !== latest.current) return;
      setRun(r); setRan(l); setOffers(list); setOpen(show ?? r.steps[0].offer);
    } catch (e) { if (mine === latest.current) setError((e as Error).message); }
    finally { if (mine === latest.current) setBusy(false); }
  };
  const start = async () => {
    setError(""); setBusy(true);
    try {
      const s = await call<Sample>("sample");
      const u = await call<Understood>("request", { text: s.request, today: s.today });
      const l = withRequest({ ...BLANK, height: 140, weight: null, colour: null, most: 40, by: null, today: s.today }, u);
      setSample(s); setText(s.request); setLimits(l); setOwn("");
      await shop(l, s.listings);
    } catch (e) { setError((e as Error).message); setBusy(false); }
  };
  useEffect(() => { start(); }, []);

  if (!sample || !limits) return <main><h1>Shopping agent listing check</h1>{error ? <p className="error" role="alert">{error} <button onClick={start}>Try again</button></p> : <p>Opening the sample…</p>}</main>;
  const end = run && outcome(run, offers);
  const step = run?.steps.find((s) => s.offer === open) ?? run?.rest.find((s) => s.offer === open);
  const shown = offers.find((o) => o.id === open);
  const bought = run?.end === "buy" ? offers.find((o) => o.id === run.offer) : undefined;
  const change = (id: string, next: string) => shop(limits, offers.map((o) => (o.id === id ? { ...o, text: next } : o)), id);
  const add = () => {
    if (!own.trim()) return setError("Paste a listing first.");
    if (offers.length >= 8) return setError("Eight offers are the most. Reset the sample to start again.");
    const made = { ...nextId(offers), english: "Your listing", text: own.trim(), answer: "" };
    setOwn(""); shop(limits, [...offers, made], made.id);
  };
  return (
    <main>
      <header>
        <div><h1>Shopping agent listing check</h1>
          <p>An AI agent shops for an American customer on Chinese offers. Before it may pay, code holds each offer against the customer's conditions and shows the Chinese line that proves it.</p></div>
        <button onClick={start} disabled={busy}>Reset sample data</button>
      </header>
      {error && <p className="error" role="alert">{error}</p>}
      {end && <section className={`end ${end.tone}`} aria-live="polite"><h2>{end.title}</h2><p>{end.text}</p></section>}

      <Request text={text} setText={setText} limits={limits} setLimits={setLimits} busy={busy} setError={setError} shop={(l) => shop(l, offers)}
        stale={!!ran && JSON.stringify(ran) !== JSON.stringify(limits)} />

      {run && ran && <section className="panel"><h2>2. What the agent picked, in order</h2>
        <p className="note">{whoPicked(run)} Each refusal goes back to the agent, then it picks again.</p>
        <ol className="steps">{run.steps.map((s) => { const o = offers.find((x) => x.id === s.offer)!; const bad = s.check.conditions.filter((c) => c.result === (s.check.decision === "ask" ? "open" : "fail")); return (
          <li key={s.offer}><button className={`step ${s.check.decision}`} aria-pressed={open === s.offer} onClick={() => setOpen(s.offer)}>
            <b>{o.name}</b><span className="answer">{MARK[s.check.decision === "buy" ? "pass" : s.check.decision === "ask" ? "open" : "fail"]} {DECISION[s.check.decision]}</span>
            <small>{s.check.decision === "buy" ? `${money(s.check.total!.usd)} for everything` : bad.map((c) => c.label).join(", ")}</small></button></li>); })}
          {run.rest.map((s) => <li key={s.offer}><button className="step" aria-pressed={open === s.offer} onClick={() => setOpen(s.offer)}>
            <b>{offers.find((x) => x.id === s.offer)!.name}</b><span className="answer">Not needed</span>
            <small>The agent stopped before it. Alone: {DECISION[s.check.decision].toLowerCase()}</small></button></li>)}</ol>
        {step && shown && <OfferDetail key={shown.id + shown.text} offer={shown} step={step} busy={busy} change={(t) => change(shown.id, t)} />}
      </section>}

      {run && ran && bought && <Checkout key={bought.id + bought.text + JSON.stringify(ran)} offer={bought} check={run.steps.at(-1)!.check} limits={ran} busy={busy}
        goOn={(live) => shop(limits, offers.map((o) => (o.id === bought.id ? { ...o, text: live } : o)), bought.id)} />}

      <section className="panel"><h2>{bought ? "4" : "3"}. Add your own listing</h2>
        <p>Paste the Chinese text of a product page, one fact per line. The size lines need a price, like <code lang="zh">140码：身高135-145cm，¥129</code>.</p>
        <textarea lang="zh" aria-label="Your listing" rows={5} maxLength={4000} value={own} onChange={(e) => setOwn(e.target.value)} />
        <button onClick={add} disabled={busy}>Add it and shop again</button>
      </section>
    </main>
  );
}
