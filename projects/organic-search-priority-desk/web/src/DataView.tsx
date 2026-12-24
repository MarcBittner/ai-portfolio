import { useState } from "react";
import { ctrAt } from "./core/model";
import { TYPES, TYPE_NAME } from "./core/types";
import type { Curve, Push, Settings } from "./core/types";
import { NumberBox } from "./ListView";
import { load } from "./state";
import type { State, Texts } from "./state";

const BOXES: [keyof Texts, string, string, boolean][] = [
  ["prev", "Earlier period", "Search Console rows with page, query, clicks, impressions, position. Use the same number of days as the latest period.", true],
  ["cur", "Latest period", "The same columns. Rows with an empty query are counted as hidden queries.", true],
  ["tracker", "AI answer tracker", "query, aio_before, aio_now (none, shown or cited), then chatgpt, perplexity, gemini (cited or not cited). May stay empty.", false],
  ["revenue", "Shop revenue from organic visits", "page, sessions, revenue. Pages with fewer than 100 sessions use the shop figure below. May stay empty.", false],
];
const pushText = (list: Push[]) => list.map((p) => [p.date, p.channel, p.topic].join(", ")).join("\n");
const readPushes = (text: string): Push[] => text.split("\n").map((l) => l.split(",").map((x) => x.trim()))
  .filter((p) => p[2]).slice(0, 10).map(([date, channel, ...topic]) => ({ date, channel, topic: topic.join(" ") }));

export function DataView({ state, curve, notes, onLoad }: { state: State; curve: Curve; notes: string[]; onLoad: (s: State) => void }) {
  const [texts, setTexts] = useState(state.texts);
  const [s, setS] = useState<Settings>(state.settings);
  const [brand, setBrand] = useState(state.settings.brandTerms.join(", "));
  const [pushes, setPushes] = useState(pushText(state.settings.pushes));
  const [error, setError] = useState("");
  const put = (p: Partial<Settings>) => setS({ ...s, ...p });
  const moved = (Object.keys(texts) as (keyof Texts)[]).some((k) => texts[k] !== state.texts[k]);

  const rank = () => {
    try {
      load(texts);
    } catch (e) {
      return setError((e as Error).message);
    }
    const settings = { ...s, brandTerms: brand.split(",").map((b) => b.trim()).filter(Boolean), pushes: readPushes(pushes) };
    if (moved && state.sample) {
      const same = (k: "prevLabel" | "curLabel" | "launchBy") => settings[k] === state.settings[k];
      if (same("prevLabel")) settings.prevLabel = "the earlier period";
      if (same("curLabel")) settings.curLabel = "The latest period";
      if (same("launchBy")) settings.launchBy = new Date(Date.now() + 14 * 86_400_000).toISOString().slice(0, 10);
      if (texts.cur !== state.texts.cur && pushes === pushText(state.settings.pushes)) settings.pushes = [];
    }
    // Requests, edits and past results belong to the site they were made for.
    onLoad(moved
      ? { ...state, texts, sample: false, settings, requests: [], edits: {}, tried: {}, commitment: null, after: null, last: null }
      : { ...state, settings, commitment: null, after: null });
  };
  const file = (k: keyof Texts) => async (e: { target: HTMLInputElement }) => {
    const f = e.target.files?.[0];
    if (!f) return;
    if (f.size > 20_000_000) return setError(`${f.name} is larger than 20 MB. Filter it first.`);
    setTexts({ ...texts, [k]: await f.text() });
  };

  return (
    <form className="data" onSubmit={(e) => { e.preventDefault(); rank(); }}>
      <h1>Use your own exports</h1>
      <p>Everything here is read in this browser tab. The boxes hold the sample now. Replace them, or change a few rows and see what moves.</p>
      {notes.map((n) => <p key={n} className="warn">{n}</p>)}
      <div className="boxes">
        {BOXES.map(([k, name, help, must]) => (
          <div key={k}>
            <label>{name}<textarea rows={9} spellCheck={false} required={must} value={texts[k]} onChange={(e) => setTexts({ ...texts, [k]: e.target.value })} /></label>
            <p className="help">{help}</p>
            <label className="file">Or choose a CSV file<input type="file" accept=".csv,.tsv,.txt" onChange={file(k)} /></label>
          </div>
        ))}
      </div>
      <h2>What the numbers mean here</h2>
      <div className="settings">
        <label>Brand terms, with commas<input value={brand} onChange={(e) => setBrand(e.target.value)} /></label>
        <label>Videos and mailings, one per line: date, channel, topic<textarea rows={3} value={pushes} onChange={(e) => setPushes(e.target.value)} /></label>
        <label>Name of the earlier period<input value={s.prevLabel} maxLength={60} onChange={(e) => put({ prevLabel: e.target.value })} /></label>
        <label>Name of the latest period<input value={s.curLabel} maxLength={60} onChange={(e) => put({ curLabel: e.target.value })} /></label>
        <label>Launch by<input type="date" value={s.launchBy} onChange={(e) => put({ launchBy: e.target.value })} /></label>
        <label>Value of an article click, $<NumberBox value={s.articleClickValue} step={0.01} onChange={(n) => put({ articleClickValue: n })} /></label>
        <label>Value of a shop click, $<NumberBox value={s.shopClickValue} step={0.01} onChange={(n) => put({ shopClickValue: n })} /></label>
        <label>Value of being cited on 1,000 searches, $<NumberBox value={s.answerValue} step={0.5} onChange={(n) => put({ answerValue: n })} /></label>
        <label>Extra clicks a cited page gets, %<NumberBox value={Math.round(s.citedLift * 100)} max={500} onChange={(n) => put({ citedLift: n / 100 })} /></label>
        <label>Batch quick jobs worth less than, $<NumberBox value={s.batchBelow} onChange={(n) => put({ batchBelow: n })} /></label>
      </div>
      <h2>Success rates</h2>
      <p className="help">The share of the lost clicks or missing citations that each kind of work wins back. These starting rates are assumptions. Real results replace them step by step.</p>
      <div className="settings">
        {TYPES.map((k) => <label key={k}>{TYPE_NAME[k]}, %<NumberBox value={Math.round(s.rates[k] * 100)} max={100} onChange={(n) => put({ rates: { ...s.rates, [k]: n / 100 } })} /></label>)}
      </div>
      <p className="help">
        Click curve: {curve.source === "fitted" ? `fitted to this site's non-branded rows without an AI answer, ${curve.bins} positions` : "a standard one, because these rows are too few to fit"}.
        It gives {(ctrAt(curve, 1) * 100).toFixed(0)}% of searches a click at position 1, {(ctrAt(curve, 3) * 100).toFixed(1)}% at position 3 and {(ctrAt(curve, 8) * 100).toFixed(1)}% at position 8.
      </p>
      {error && <p className="error" role="alert">{error}</p>}
      <button className="main">Rank this data</button>
    </form>
  );
}
