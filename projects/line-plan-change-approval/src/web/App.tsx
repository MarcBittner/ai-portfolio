import { useEffect, useRef, useState } from "react";
import type { Meta, View } from "../server/view";
import { get, post } from "./api";
import { Cards } from "./Cards";
import { Figures } from "./Figures";
import { Plan } from "./Plan";
import { RecordPanel } from "./Record";
import { Sentence } from "./Sentence";
import { Tour } from "./Tour";

export type Send = (path: string, body?: object) => Promise<boolean>;

export function App() {
  const [meta, setMeta] = useState<Meta | null>(null);
  const [view, setView] = useState<View | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [sample, setSample] = useState("");
  const [sentence, setSentence] = useState(false);
  const [tour, setTour] = useState<number | null>(null);
  const busy = useRef(false);
  const results = useRef<HTMLDivElement>(null);

  useEffect(() => {
    Promise.all([get<Meta>("/api/meta"), get<View>("/api/view")])
      .then(([m, v]) => { setMeta(m); setView(v); setSample(m.samples[0].id); })
      .catch((e) => setError(e.message));
  }, []);

  if (!meta || !view) return <main><p role="status">{error ?? "Loading the season…"}</p></main>;

  const send: Send = async (path, body) => {
    if (busy.current) return false;
    busy.current = true;
    const r = await post(path, body);
    busy.current = false;
    if (r.view) setView(r.view);
    setError(r.error);
    return !r.error;
  };
  const ask = async (withSentence: boolean) => {
    if (await send("/api/run", { sample, sentence: withSentence })) {
      setTimeout(() => results.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 50);
    }
  };
  const reset = async () => {
    if (!(await send("/api/reset"))) return;
    setSample(meta.samples[0].id);
    setSentence(false);
    setTour(null);
    window.scrollTo({ top: 0 });
  };
  const request = view.request;

  return (
    <>
      <main className={tour === null ? "" : "touring"}>
        <div className="bar">
          <span>Spring line plan of a made-up clothing brand</span>
          <span>
            <button className="link" onClick={() => setTour(1)}>Show me how (4 steps)</button>
            <button className="link" onClick={reset}>Reset sample data</button>
          </span>
        </div>

        <header id="ask">
          <h1>Which of the assistant's changes do you take?</h1>
          <p className="lede">
            A <b>line plan</b> lists everything a brand will sell in a season. An assistant proposes changes to
            24 spring items. Nothing moves until you say yes.
          </p>
          <div className="askrow">
            <label>
              What goes in: your request
              <select value={sample} onChange={(e) => setSample(e.target.value)}>
                {meta.samples.map((s) => <option key={s.id} value={s.id}>{s.text}</option>)}
              </select>
            </label>
            <button className="primary" onClick={() => ask(sentence)}>Ask the assistant</button>
          </div>
          <p className="chosen">“{meta.samples.find((s) => s.id === sample)?.text}”</p>
          <p className="out">What comes out: proposed changes, each with its reason, its effect on the season, and a yes or no.</p>
          {view.changed && <p className="warn">Asking again starts from the sample plan. Your yeses and edits are put back first.</p>}
        </header>

        {error && (
          <div className="error" role="alert">
            {error} <button onClick={() => setError(null)}>Close</button>
          </div>
        )}

        <div ref={results} />
        <Figures season={view.season} title={request ? "The season now, with what you have taken" : "The season now"} smallest={meta.smallestOrder} />
        <p className="fine">
          Brand, items, prices and fabrics are made up, and so is the mill's smallest order of 3,000 yards (the mill
          makes the fabric). The assistant's turns are recorded answers of a Claude model; its tools run on the plan each time.
        </p>

        <section id="changes">
          {request && <Cards request={request} send={send} />}
        </section>
        <RecordPanel view={view} send={send} />
        <Plan view={view} meta={meta} send={send} />
        <Sentence view={view} meta={meta} on={sentence} setOn={setSentence} run={ask} />
      </main>
      {tour !== null && <Tour step={tour} setStep={setTour} />}
    </>
  );
}
