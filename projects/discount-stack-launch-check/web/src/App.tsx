import { useEffect, useMemo, useState } from "react";
import { MAX_CARTS, parseCarts } from "./carts";
import type { Option, Result } from "./check";
import { dollars, groups, type Group } from "./groups";
import { functionInput } from "./input";
import { isRepaired, REPAIRS, repair } from "./repairs";
import { CODES, DRAFT, sampleCarts, SETTINGS } from "./sample";
import type { Cart, Settings } from "./types";
import type { Reply } from "./worker";

const SAMPLE = sampleCarts();
const KEY = "launch-check";

/** Work in progress is kept for this tab only, so a reload does not lose it. */
function restore(): { code: string; settings: Settings; carts: Cart[] } {
  const start = { code: DRAFT, settings: SETTINGS, carts: SAMPLE };
  try {
    const saved = JSON.parse(sessionStorage.getItem(KEY) ?? "null");
    if (!saved) return start;
    return { code: String(saved.code), settings: { ...SETTINGS, ...saved.settings }, carts: saved.carts ? parseCarts(saved.carts) : SAMPLE };
  } catch {
    return start;
  }
}

export function App() {
  const [first] = useState(restore);
  const [code, setCode] = useState(first.code);
  const [live, setLive] = useState(first.code);
  const [settings, setSettings] = useState(first.settings);
  const [carts, setCarts] = useState(first.carts);
  const [result, setResult] = useState<Result | null>(null);
  const [options, setOptions] = useState<Option[] | null | undefined>(undefined);
  const [busy, setBusy] = useState(true);
  const [failed, setFailed] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const [resets, setResets] = useState(0);

  useEffect(() => {
    setBusy(true);
    setFailed("");
    setOptions(undefined);
    const worker = new Worker(new URL("./worker.ts", import.meta.url), { type: "module" });
    const timer = setTimeout(() => {
      worker.terminate();
      setBusy(false);
      setOptions(null);
      setFailed("The check took longer than 40 seconds and was stopped. Look for a loop that does not end.");
    }, 40_000);
    const stop = () => {
      clearTimeout(timer);
      worker.terminate();
    };
    worker.onmessage = ({ data }: MessageEvent<Reply>) => {
      if ("result" in data) {
        setResult(data.result);
        setBusy(false);
      } else {
        setOptions(data.options);
        stop();
      }
    };
    worker.onerror = () => {
      stop();
      setBusy(false);
      setOptions(null);
      setFailed("The check could not run in this browser. It needs WebAssembly.");
    };
    worker.postMessage({ code: live, carts, codes: CODES, settings });
    return stop;
  }, [live, carts, settings]);

  useEffect(() => {
    try {
      sessionStorage.setItem(KEY, JSON.stringify({ code, settings, carts: carts === SAMPLE ? null : JSON.stringify(carts) }));
    } catch {
      // A full or blocked store only costs the reload.
    }
  }, [code, settings, carts]);

  const set = (next: Partial<Settings>) => setSettings({ ...settings, ...next });
  const run = (next: string) => {
    setCode(next);
    setLive(next);
  };
  const reset = () => {
    setSettings(SETTINGS);
    setCarts(SAMPLE);
    run(DRAFT);
    setOpen(null);
    setResets(resets + 1);
  };
  const rows = useMemo(() => (result ? groups(result.below, result.missed, CODES, settings) : []), [result, settings]);
  const n = carts.length;

  return (
    <main>
      <header>
        <div>
          <p className="name">Discount stack launch check</p>
          <h1>Can this discount go live on Friday?</h1>
          <p>Runs your Shopify discount function over last week's {n} carts, stacks it with the subscription price and the codes already live, and finds the carts that lose money or miss the offer.</p>
        </div>
        <button className="plain" onClick={reset}>Reset sample data</button>
      </header>

      <section className={`answer ${busy || !result ? "busy" : result.ready ? "yes" : "no"}`} aria-live="polite">
        {failed ? <h2>{failed}</h2> : !result ? <h2>Running the function over {n} carts…</h2> : (
          <>
            <h2>{busy ? "Running again…" : result.ready ? `Yes, it does what the advert says. ${result.today > result.launch ? `It costs ${dollars(result.today - result.launch)} on these carts.` : ""}` : "No, not like this."}</h2>
            <ul className="faults">
              <li className={result.below.length ? "bad" : "good"}><strong data-testid="below">{result.below.length}</strong><span>carts sell below your floor, and did not before the launch</span></li>
              <li className={result.missed.length ? "bad" : "good"}><strong data-testid="missed">{result.missed.length}</strong><span>of {result.qualify} carts that were promised the offer do not get it</span></li>
              <li className={result.crashed ? "bad" : "good"}><strong data-testid="crashed">{result.crashed}</strong><span>carts make the function fail</span></li>
            </ul>
            <p>Left after goods, shipping and card fees: <b>{dollars(result.today)}</b> on these carts today, <b>{dollars(result.launch)}</b> with the launch.
              {result.growth === null ? " No growth in orders pays for that." : result.growth > 0.0005 ? ` It takes ${(result.growth * 100).toFixed(1)}% more orders of the same kind to earn the difference back.` : ""}
              {result.belowToday > 0 && ` ${result.belowToday} carts are below the floor today already and are not counted above.`}</p>
          </>
        )}
      </section>

      <section>
        <h3>Carts that go wrong</h3>
        {rows.length > 0 && <p>Press a row for the receipt. The repairs are further down, beside the function.</p>}
        {rows.length === 0 && result && <p>None.</p>}
        {rows.slice(0, 30).map((g) => <Row key={g.key} group={g} settings={settings} open={open === g.key} onToggle={() => setOpen(open === g.key ? null : g.key)} />)}
        {rows.length > 30 && <p>{rows.length - 30} more kinds of cart are not listed.</p>}
      </section>

      <div className="two">
        <section>
          <h3>The offer</h3>
          <div className="fields">
            <Num label="Bags to buy" value={settings.minQuantity} min={1} max={99} onChange={(minQuantity) => set({ minQuantity })} />
            <Num label="Percent off" value={settings.percentage} min={1} max={100} onChange={(percentage) => set({ percentage })} />
          </div>
          <Tick label="Combines with order codes (WELCOME20)" checked={settings.combinesWith.orderDiscounts} onChange={(orderDiscounts) => set({ combinesWith: { ...settings.combinesWith, orderDiscounts } })} />
          <Tick label="Combines with product codes (CHEWS5)" checked={settings.combinesWith.productDiscounts} onChange={(productDiscounts) => set({ combinesWith: { ...settings.combinesWith, productDiscounts } })} />
          <Tick label="Advertised to subscribers too" checked={settings.includeSubscriptions} onChange={(includeSubscriptions) => set({ includeSubscriptions })} />
          <h4>What an order costs you</h4>
          <div className="fields">
            <Num label="Ship and pack, per order ($)" value={settings.perOrderCost} min={0} max={999} step={0.5} onChange={(perOrderCost) => set({ perOrderCost })} />
            <Num label="Freight, per bag ($)" value={settings.perBagCost} min={0} max={999} step={0.5} onChange={(perBagCost) => set({ perBagCost })} />
            <Num label="Lowest profit to accept ($)" value={settings.floor} min={-999} max={999} step={0.5} onChange={(floor) => set({ floor })} />
          </div>
          <h4>Codes already live</h4>
          <ul className="codes">{CODES.map((c) => <li key={c.code}><b>{c.code}</b>: {c.title}. Combines with product discounts: {c.combinesWith.productDiscounts ? "yes" : "no"}, order discounts: {c.combinesWith.orderDiscounts ? "yes" : "no"}.</li>)}</ul>
        </section>

        <section>
          <h3>The function</h3>
          <textarea className="code" aria-label="Function code" spellCheck={false} value={code} onChange={(e) => setCode(e.target.value)} rows={18} />
          <button onClick={() => setLive(code)} disabled={code === live}>{code === live ? "This code is checked" : "Run the changed code"}</button>
          <h4>Repairs</h4>
          {REPAIRS.map((r) => {
            const done = isRepaired(code, r);
            const next = repair(code, r);
            return (
              <div className="repair" key={r.id}>
                <div><b>{r.title}</b><p>{r.why}</p></div>
                <button disabled={!next} onClick={() => next && run(next)} aria-label={`Edit the code: ${r.title}`}>{done ? "In the code" : next ? "Edit the code" : "Edit by hand"}</button>
              </div>
            );
          })}
        </section>
      </div>

      <section>
        <h3>Other ways to run this offer</h3>
        <p>The code above runs again for each one, over the same carts. If the code ignores a setting, two rows come out the same.</p>
        {options === undefined ? <p>{failed || "Working them out…"}</p> : options === null ? <p>Not worked out, because the function fails on every cart.</p> : (
          <div className="scroll">
            <table>
              <thead><tr><th>Off</th><th>Order codes</th><th>Subscribers</th><th>Below floor</th><th>Miss the offer</th><th>Left after costs</th><th>Extra orders to break even</th><th /></tr></thead>
              <tbody>
                {options.map((o) => {
                  const now = o.settings.percentage === settings.percentage && o.settings.includeSubscriptions === settings.includeSubscriptions && o.settings.combinesWith.orderDiscounts === settings.combinesWith.orderDiscounts;
                  const name = `${o.settings.percentage}%, order codes ${o.settings.combinesWith.orderDiscounts ? "combine" : "do not combine"}, subscribers ${o.settings.includeSubscriptions ? "included" : "left out"}`;
                  return (
                    <tr key={name} className={o.ready ? "ready" : ""}>
                      <td>{o.settings.percentage}%</td>
                      <td>{o.settings.combinesWith.orderDiscounts ? "combine" : "do not combine"}</td>
                      <td>{o.settings.includeSubscriptions ? "included" : "left out"}</td>
                      <td>{o.below}</td><td>{o.missed}</td><td>{dollars(o.launch)}</td>
                      <td>{o.growth === null ? "cannot" : `${(o.growth * 100).toFixed(1)}%`}</td>
                      <td>{now ? "Shown above" : <button className="plain" aria-label={`Use ${name}`} onClick={() => setSettings(o.settings)}>Use</button>}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <Own key={resets} carts={carts} onUse={setCarts} />

      <section>
        <h3>How it counts</h3>
        <ul>
          <li>The subscription price comes first, then the best product discount for each line, then the order code on what is left.</li>
          <li>Two discounts stack only when each one allows the other. If they do not, the buyer gets whichever saves more.</li>
          <li>Card fees are 2.9% plus 30 cents. Tax, shipping discounts, returns and what a subscriber buys later are left out.</li>
          <li>The carts are last week's. A launch brings new buyers, and this does not guess how many.</li>
          <li>The function runs in QuickJS inside your browser. The store's own limits on instructions and size are not measured.</li>
        </ul>
      </section>
    </main>
  );
}

function Row({ group: g, settings, open, onToggle }: { group: Group; settings: Settings; open: boolean; onToggle: () => void }) {
  const [copied, setCopied] = useState("");
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(JSON.stringify(functionInput(g.cart, settings), null, 2));
      setCopied("Copied.");
    } catch {
      setCopied("The browser refused to copy.");
    }
  };
  const goods = g.launch.paid - g.launch.contribution;
  return (
    <article className="group">
      <button className="plain wide" aria-expanded={open} onClick={onToggle}>
        <span className="n">{g.count}</span>
        <span><b>{g.label}</b><br />{g.why}</span>
        <span className="tag">{g.fault === "below" ? "Loses money" : "Misses the offer"}</span>
      </button>
      {open && (
        <div className="receipt">
          <table>
            <tbody>
              <tr><td>List price</td><td>{dollars(g.launch.list)}</td></tr>
              {g.launch.steps.map((s) => <tr key={s.label}><td>{s.label}</td><td>{dollars(s.amount)}</td></tr>)}
              <tr className="total"><td>The buyer pays</td><td>{dollars(g.launch.paid)}{g.launch.list > 0 && ` (${Math.round((g.launch.paid / g.launch.list) * 100)}% of list)`}</td></tr>
              <tr><td>Goods, shipping and card fee</td><td>{dollars(-goods)}</td></tr>
              <tr className="total"><td>Left for you</td><td className={g.launch.contribution < 0 ? "minus" : ""}>{dollars(g.launch.contribution)}</td></tr>
              <tr><td>Left for you today, without the launch</td><td>{dollars(g.today.contribution)}</td></tr>
            </tbody>
          </table>
          <button className="plain" onClick={copy}>Copy this cart as function input</button> <span role="status">{copied}</span>
        </div>
      )}
    </article>
  );
}

function Num({ label, value, min, max, step = 1, onChange }: { label: string; value: number; min: number; max: number; step?: number; onChange: (n: number) => void }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const n = Number(text);
  const ok = text.trim() !== "" && Number.isFinite(n) && n >= min && n <= max && (step !== 1 || Number.isInteger(n));
  return (
    <label>{label}
      <input inputMode="decimal" value={text} aria-invalid={!ok} onChange={(e) => {
        setText(e.target.value);
        const v = Number(e.target.value);
        if (e.target.value.trim() !== "" && Number.isFinite(v) && v >= min && v <= max && (step !== 1 || Number.isInteger(v))) onChange(v);
      }} />
      {!ok && <small className="minus">{step === 1 ? "A whole number" : "A number"} from {min} to {max}. Still using {value}.</small>}
    </label>
  );
}

function Tick({ label, checked, onChange }: { label: string; checked: boolean; onChange: (v: boolean) => void }) {
  return <label className="tick"><input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} />{label}</label>;
}

function Own({ carts, onUse }: { carts: Cart[]; onUse: (c: Cart[]) => void }) {
  const [text, setText] = useState("");
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);
  const use = () => {
    try {
      const next = parseCarts(text);
      onUse(next);
      setMessage({ ok: true, text: `${next.length} carts loaded. The answer at the top uses them.` });
    } catch (e) {
      setMessage({ ok: false, text: (e as Error).message });
    }
  };
  return (
    <section>
      <h3>Use your own carts</h3>
      <p>A JSON list of up to {MAX_CARTS.toLocaleString("en-US")} carts. Lines have the shape of the function input, plus <code>unitCost</code> for the goods. A cart can carry one of the live codes as <code>code</code>. Nothing leaves this browser.</p>
      <textarea aria-label="Carts as JSON" rows={8} spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} />
      <div className="buttons">
        <button disabled={!text.trim()} onClick={use}>Check these carts</button>
        <button className="plain" onClick={() => { setText(JSON.stringify(carts.slice(0, 3), null, 2)); setMessage(null); }}>Show 3 carts as an example</button>
      </div>
      {message && <p role="status" className={message.ok ? "" : "minus"}>{message.text}</p>}
    </section>
  );
}
