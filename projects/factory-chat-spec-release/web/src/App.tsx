import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";
import { Ask } from "./Ask";
import { Evidence } from "./Evidence";
import { Match } from "./Match";
import { NewItem } from "./NewItem";
import { Release } from "./Release";
import { Talk } from "./Talk";
import type { Evaluation, Item, Lang, Sample } from "./types";
import { focus, restore, type Work } from "./view";
import { type Key, LangContext, say, useWords } from "./words";

const KEEP = "spec-release-work";
const newTab = () => `tab-${Array.from(crypto.getRandomValues(new Uint32Array(3)), (n) => n.toString(36)).join("")}`;
const read = (key: string) => {
  try { return sessionStorage.getItem(key); } catch { return null; }
};
const keep = (key: string, value: string) => {
  try { sessionStorage.setItem(key, value); } catch { /* storage may be off; the page still works until it is closed */ }
};

export function App() {
  const [lang, setLang] = useState<Lang>(read("lang") === "zh" ? "zh" : "en");
  const [sample, setSample] = useState<Sample | null>(null);
  const [work, setWork] = useState<Work | null>(() => restore(read(KEEP)));
  const [evs, setEvs] = useState<Record<string, Evaluation>>({});
  const [picked, setPicked] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);
  const [error, setError] = useState("");
  const [again, setAgain] = useState(0);
  const turn = useRef(0);
  const w = (key: Key, fill?: Record<string, string | number>) => say(lang, key, fill);

  useEffect(() => {
    keep("lang", lang);
    document.documentElement.lang = lang === "zh" ? "zh-CN" : "en";
  }, [lang]);

  useEffect(() => {
    if (sample) return;
    api.sample().then((s) => {
      setSample(s);
      setWork((old) => old ?? { tab: newTab(), items: s.items, open: 0 });
      setError("");
    }, (e: Error) => setError(e.message));
  }, [again, sample]);

  const items = work?.items;
  useEffect(() => {
    if (!work || !items) return;
    keep(KEEP, JSON.stringify(work));
    const mine = ++turn.current;
    api.evaluate(items).then((out) => {
      if (mine !== turn.current) return;
      setEvs(Object.fromEntries(items.map((i, n) => [i.sku, out[n]])));
      setError("");
    }, (e: Error) => mine === turn.current && setError(e.message));
  }, [items, again]);

  useEffect(() => { if (work) keep(KEEP, JSON.stringify(work)); }, [work]);

  const sku = work?.items[work.open]?.sku;
  const change = useCallback((f: (i: Item) => Item, on?: string) => {
    setWork((old) => old && { ...old, items: old.items.map((i) => (i.sku === (on ?? sku) ? f(i) : i)) });
  }, [sku]);

  function open(n: number) {
    setWork((old) => old && { ...old, open: n });
    setPicked(null);
    setAdding(false);
  }

  function reset() {
    if (!sample) return;
    setEvs({});
    setPicked(null);
    setAdding(false);
    setError("");
    setWork({ tab: newTab(), items: sample.items, open: 0 });
  }

  const item = work?.items[work.open];
  const ev = item && evs[item.sku];
  const row = ev && focus(ev, picked);
  const first = ev?.rows.find((r) => r.blocks);

  return (
    <LangContext.Provider value={lang}>
      <header className="top">
        <div>
          <h1>{w("title")}</h1>
          <p>{w("lede")}</p>
        </div>
        <div className="tools">
          <div className="seg" role="group" aria-label="Language 语言">
            <button aria-pressed={lang === "en"} onClick={() => setLang("en")}>English</button>
            <button aria-pressed={lang === "zh"} onClick={() => setLang("zh")}>中文</button>
          </div>
          <button onClick={reset} disabled={!sample}>{w("reset")}</button>
        </div>
      </header>

      {error && <p className="error" role="alert">{error} <button onClick={() => setAgain((n) => n + 1)}>{w("retry")}</button></p>}
      {!work || !sample ? !error && <p className="wait">{w("loading")}</p> : (
        <main>
          <nav className="items">
            {work.items.map((i, n) => {
              const e = evs[i.sku];
              return (
                <button key={i.sku} aria-current={!adding && n === work.open} onClick={() => open(n)}>
                  <b>{i.sku}</b> {i.name[lang]}
                  {e && <span className={`chip ${e.state}`}>{w(`tab_${e.state}` as Key)}</span>}
                </button>
              );
            })}
            <button className="own" aria-current={adding} onClick={() => setAdding(true)}>{w("own")}</button>
          </nav>

          {adding ? (
            <NewItem fields={sample.fields} taken={work.items.map((i) => i.sku)} onAdd={(i) => {
              setWork({ ...work, items: [...work.items, i], open: work.items.length });
              setPicked(null);
              setAdding(false);
            }} />
          ) : item && ev && row ? (
            <>
              <section className={`verdict ${ev.state}`} aria-live="polite">
                <div>
                  <h2>{w(ev.state)}{ev.blockers.length > 0 && <small> {ev.blockers.length === 1 ? w("open1") : w("openN", { n: ev.blockers.length })}</small>}</h2>
                  {first ? <p><b>{first.label[lang]}.</b> {first.reason[lang]}</p>
                    : ev.to_read.length > 0 ? <p>{w("to_read")}: “{item.messages.find((m) => m.id === ev.to_read[0].msg)?.text}”</p> : null}
                </div>
                <p className="stake"><b>{ev.quantity[lang]}</b>{ev.value !== null && <span>¥{ev.value.toLocaleString("en-US")}</span>}</p>
              </section>
              <Limits key={item.sku} item={item} change={change} />
              <div className="desk">
                <div className="col">
                  <Match ev={ev} open={row.field} onOpen={setPicked} />
                  <Release key={item.sku} item={item} ev={ev} tab={work.tab} change={change} />
                  <Talk key={`t${item.sku}`} item={item} ev={ev} row={row} model={sample.model} change={change} />
                </div>
                <div className="col">
                  <Evidence key={item.sku + row.field} item={item} ev={ev} row={row} change={change} />
                  <Ask key={`a${item.sku}`} item={item} ev={ev} model={sample.model} change={change} onAdded={() => setPicked(null)} />
                </div>
              </div>
            </>
          ) : !error && <p className="wait">{w("loading")}</p>}
        </main>
      )}
    </LangContext.Provider>
  );
}

function Limits({ item, change }: { item: Item; change: (f: (i: Item) => Item) => void }) {
  const { w } = useWords();
  const box = (key: "qty" | "max_price" | "max_lead", step: string) => (
    <label key={key}>{w(key)}
      <input type="number" min="0" step={step} defaultValue={item[key] ?? ""} onChange={(e) => {
        const n = Number(e.target.value);
        const top = key === "max_lead" ? 1000 : 1e7;
        const whole = key !== "max_price";
        const bad = e.target.value === "" ? key === "qty" : !(n > 0 && n <= top) || (whole && !Number.isInteger(n));
        e.target.setAttribute("aria-invalid", String(bad));
        if (!bad) change((i) => ({ ...i, [key]: e.target.value === "" ? null : n }));
      }} />
    </label>
  );
  return <div className="limits">{box("qty", "1")}{box("max_price", "0.01")}{box("max_lead", "1")}</div>;
}

