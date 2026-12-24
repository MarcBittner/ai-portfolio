import { useState } from "react";
import type { Update } from "./App";
import { parseFeatures, parseRequests, parseResults, parseRows } from "./engine/csv";
import { factorFor, KINDS, parseRates, visitWorth } from "./engine/forecast";
import type { Kind, Settings } from "./engine/types";
import type { Raw, State } from "./store";
import { NumberBox } from "./ui";

const BOXES: { key: keyof Raw; name: string; button: string; help: string; apply: (s: State, t: string) => State; count: (s: State) => string }[] = [
  { key: "rows", name: "Search export", button: "Use this search export", help: "Search Console by query and page, 28 days: query, page, clicks, impressions, position. Add prior_clicks for the 28 days before a loss, needed for redirect and canonical fixes.",
    apply: (s, t) => ({ ...s, desk: { ...s.desk, rows: parseRows(t) } }), count: (s) => `Rows in use: ${s.desk.rows.length}` },
  { key: "features", name: "AI Overview tracker", button: "Use this tracker", help: "From your rank tracker: query, ai_overview (yes or no), cited (yes or no). A search that is not listed counts as having no AI Overview.",
    apply: (s, t) => ({ ...s, desk: { ...s.desk, features: parseFeatures(t) } }), count: (s) => `Searches in use: ${Object.keys(s.desk.features).length}` },
  { key: "requests", name: "Requests", button: "Use these requests", help: `title, from, kind (${Object.keys(KINDS).join(", ")}), pages (spaces between), wording, sells (yes if the page links to a product), dev, content, seo, terms (for a new page: words: 1200 | more words: 800).`,
    apply: (s, t) => ({ ...s, loud: null, desk: { ...s.desk, requests: parseRequests(t) } }), count: (s) => `Requests in use: ${s.desk.requests.length}` },
  { key: "results", name: "Finished work", button: "Use this finished work", help: "One line a week: change, kind, forecast (full gain, visits a month), week, phase (before or after), branded, changed, comparison. At least 4 weeks on each side. Loading it clears the results used so far.",
    apply: (s, t) => ({ ...s, shipped: parseResults(t), desk: { ...s.desk, learned: [] } }), count: (s) => `Changes in use: ${s.shipped.length}` },
];

export function DataView({ state, update }: { state: State; update: Update }) {
  const s = state.desk.settings;
  const set = (label: string, x: Partial<Settings>) => update(label, (st) => ({ ...st, desk: { ...st.desk, settings: { ...st.desk.settings, ...x } } }));
  return (
    <>
      <section className="lead"><h1>Your numbers, your rules</h1><p>The starting click rates and success shares are assumptions. Put in your own click rates here. Each result you use corrects the success share.</p></section>
      <section className="panel"><h2>Worth, click rates and brand</h2>
        <div className="settings">
          <NumberBox label="One health article visit, $" value={s.articleVisit} max={100} step={0.01} onChange={(n) => set(`An article visit is worth $${n}`, { articleVisit: n })} />
          <NumberBox label="Shop visits that order, %" value={s.shopConversion} max={100} step={0.1} onChange={(n) => set(`${n}% of shop visits order`, { shopConversion: n })} />
          <NumberBox label="Average order, $" value={s.orderValue} max={10000} onChange={(n) => set(`An order is $${n}`, { orderValue: n })} />
          <NumberBox label="More orders from faster pages, %" value={s.speedLift} max={100} step={0.5} onChange={(n) => set(`Speed lift is ${n}%`, { speedLift: n })} />
          <NumberBox label="Batch jobs worth less than, $" value={s.smallValue} max={1000000} step={100} onChange={(n) => set(`Jobs under $${n} are batched`, { smallValue: n })} />
          <NumberBox label="Clicks left under an AI Overview, not cited, %" value={Math.round(s.aioUncited * 100)} max={100} onChange={(n) => set(`${n}% of clicks stay when not cited`, { aioUncited: n / 100 })} />
          <NumberBox label="Clicks left under an AI Overview, cited, %" value={Math.round(s.aioCited * 100)} max={100} onChange={(n) => set(`${n}% of clicks stay when cited`, { aioCited: n / 100 })} />
          <TextBox label="Click rate at positions 1 to 10, %" value={s.topRates.map((r) => +(r * 100).toFixed(2)).join(", ")} onSave={(t) => set("Click rates changed", { topRates: parseRates(t) })} />
          <TextBox label="Brand words, commas between" value={s.brandTerms.join(", ")} onSave={(t) => set("Brand words changed", { brandTerms: t.split(",").map((x) => x.trim()).filter(Boolean) })} />
          <TextBox label="Shop host name" value={s.shopHost} onSave={(t) => set("Shop host changed", { shopHost: t.trim().toLowerCase().replace(/^https?:\/\//, "").split("/")[0] })} />
        </div>
        <p>A shop visit is worth ${visitWorth(true, s).toFixed(2)}, an article visit ${s.articleVisit.toFixed(2)}.</p>
      </section>
      <section className="panel"><h2>How a gain is worked out</h2>
        <div className="scroll"><table><thead><tr><th>Kind of work</th><th>Full gain</th><th className="n">Comes true</th><th className="n">Results used</th><th className="n">Shows after</th></tr></thead>
          <tbody>{(Object.keys(KINDS) as Kind[]).map((k) => <tr key={k}><td>{KINDS[k].name}</td><td>{KINDS[k].rule}</td><td className="n">{Math.round(factorFor(k, state.desk.learned) * 100)}%</td><td className="n">{state.desk.learned.filter((l) => l.kind === k).length}</td><td className="n">{KINDS[k].lagWeeks} weeks</td></tr>)}</tbody></table></div>
      </section>
      {BOXES.map((b) => <Box key={b.key} box={b} state={state} update={update} />)}
    </>
  );
}

function TextBox({ label, value, onSave }: { label: string; value: string; onSave: (t: string) => void }) {
  const [t, setT] = useState(value);
  const [error, setError] = useState("");
  const save = () => { if (t === value) { setError(""); return; } try { onSave(t); setError(""); } catch (e) { setError((e as Error).message); } };
  return <label className="num">{label}<input value={t} onChange={(e) => setT(e.target.value)} onBlur={save} onKeyDown={(e) => { if (e.key === "Enter") e.currentTarget.blur(); }} />{error && <em className="error" role="alert">Not used: {error}</em>}</label>;
}

function Box({ box, state, update }: { box: (typeof BOXES)[number]; state: State; update: Update }) {
  const [text, setText] = useState(state.raw[box.key]);
  const [error, setError] = useState("");
  const use = () => {
    try { box.apply(state, text); setError(""); update(`${box.name} loaded`, (s) => ({ ...box.apply(s, text), raw: { ...s.raw, [box.key]: text } })); }
    catch (e) { setError((e as Error).message); }
  };
  const file = async (f: File | undefined) => {
    if (!f) return;
    if (f.size > 3_000_000) { setError("The file is over 3 MB"); return; }
    setText(await f.text()); setError("");
  };
  return (
    <section className="panel"><h2>{box.name}</h2><p className="muted">{box.help}</p>
      <textarea className="csv" aria-label={box.name} rows={8} spellCheck={false} wrap="off" value={text} onChange={(e) => setText(e.target.value)} />
      {error && <p className="error" role="alert">Not loaded, the list is unchanged. {error}</p>}
      <div className="tools"><button className="primary" onClick={use}>{box.button}</button><label className="file">Open a CSV file<input type="file" accept=".csv,.tsv,.txt,text/csv" onChange={(e) => { void file(e.target.files?.[0]); e.target.value = ""; }} /></label><span className="muted">{box.count(state)}</span></div>
    </section>
  );
}
