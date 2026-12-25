import { useEffect, useMemo, useRef, useState } from "react";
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
const TAGS: Record<Group["fault"], string> = { loss: "Loses money", floor: "Below your floor", missed: "Misses the offer", extra: "Gets too much", failed: "Function fails" };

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
  const [noOptions, setNoOptions] = useState("");
  const [away, setAway] = useState(false);
  const answer = useRef<HTMLElement>(null);
  const repairs = useRef<HTMLHeadingElement>(null);

  // The edits are made far below the answer, so a bar repeats it while it is out of view.
  useEffect(() => {
    const seen = new IntersectionObserver(([e]) => setAway(!e.isIntersecting));
    seen.observe(answer.current!);
    return () => seen.disconnect();
  }, []);

  useEffect(() => {
    setBusy(true);
    setFailed("");
    setOptions(undefined);
    const worker = new Worker(new URL("./worker.ts", import.meta.url), { type: "module" });
    let answered = false;
    const fail = (why: string) => {
      stop();
      setBusy(false);
      setOptions(null);
      setNoOptions(answered ? "Not worked out. The code is too slow to run again for every row." : "Not worked out, because the check did not finish.");
      if (answered) return;
      setResult(null);
      setFailed(why);
    };
    const timer = setTimeout(() => fail("The check took longer than 40 seconds and was stopped. Look for a loop that does not end."), 40_000);
    const stop = () => {
      clearTimeout(timer);
      worker.terminate();
    };
    worker.onmessage = ({ data }: MessageEvent<Reply>) => {
      if ("result" in data) {
        answered = true;
        setResult(data.result);
        setBusy(false);
      } else {
        setOptions(data.options);
        setNoOptions("Not worked out, because the function fails on every cart.");
        stop();
      }
    };
    worker.onerror = () => fail("The check could not run in this browser. It needs WebAssembly.");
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
  const rows = useMemo(() => (result ? groups(result, CODES, settings) : []), [result, settings]);
  const n = carts.length;
  const floor = settings.floor === 0 ? "sell at a loss" : `leave less than ${dollars(settings.floor * 100)}`;
  const verdict = failed ? "No answer" : busy || !result ? "Running…" : result.ready ? "Yes, it can go live" : "No, not like this";

  return (
    <main>
      <header>
        <div>
          <p className="name">Discount stack launch check</p>
          <h1>Can this discount go live on Friday?</h1>
          <p>For the engineer who ships a Shopify discount function. It runs your code over {carts === SAMPLE ? `a week of ${n} invented` : `your ${n}`} carts, together with the subscription price and the codes already live, and shows which carts go wrong.</p>
        </div>
      </header>

      <section ref={answer} className={`answer ${busy || !result ? "busy" : result.ready ? "yes" : "no"}`} aria-live="polite">
        {failed ? <h2>{failed}</h2> : !result ? <h2>Running the function over {n} carts…</h2> : (
          <>
            <h2>{busy ? "Running again…" : result.ready ? `Yes. The launch breaks no cart here. ${result.today > result.launch ? `It costs ${dollars(result.today - result.launch)} on these carts.` : ""}` : "No, not like this."}</h2>
            <ul className="faults">
              <li className={result.below.length ? "bad" : "good"}><strong data-testid="below">{result.below.length}</strong><span>carts {floor} with the launch, but not today</span></li>
              <li className={result.missed.length ? "bad" : "good"}><strong data-testid="missed">{result.missed.length}</strong><span>of {result.qualify} carts that qualify get less than the advert says</span></li>
              <li className={result.extra.length ? "bad" : "good"}><strong data-testid="extra">{result.extra.length}</strong><span>carts get more than the advert says</span></li>
              <li className={result.crashed ? "bad" : "good"}><strong data-testid="crashed">{result.crashed}</strong><span>carts make the function fail</span></li>
            </ul>
            <p>Left after goods, shipping and card fees: <b>{dollars(result.today)}</b> on these carts today, <b>{dollars(result.launch)}</b> with the launch.
              {result.growth === null ? " No growth in orders pays for that." : result.growth > 0.0005 ? ` It takes ${(result.growth * 100).toFixed(1)}% more orders, in the same mix, to earn the difference back.` : ""}
              {result.belowToday > 0 && ` Already today, carts that ${floor}: ${result.belowToday}. They are not counted above.`}
              {result.unknownCodes > 0 && ` Carts with a code this page does not know: ${result.unknownCodes}. They are priced without that code.`}</p>
            {!result.ready && !busy && <button onClick={() => repairs.current?.scrollIntoView({ behavior: "smooth" })}>Go to the repairs</button>}
          </>
        )}
      </section>

      <section>
        <h3>Carts that go wrong</h3>
        {rows.length > 0 && <p>Press a row for its receipt, from list price to what is left for you.</p>}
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
            <Num label="Least to keep per order ($)" value={settings.floor} min={-999} max={999} step={0.5} onChange={(floor) => set({ floor })} />
          </div>
          <h4>Codes already live</h4>
          <ul className="codes">{CODES.map((c) => <li key={c.code}><b>{c.code}</b>: {c.title}. Combines with product discounts: {c.combinesWith.productDiscounts ? "yes" : "no"}, order discounts: {c.combinesWith.orderDiscounts ? "yes" : "no"}.</li>)}</ul>
        </section>

        <section>
          <h3>The function</h3>
          <textarea className="code" aria-label="Function code" spellCheck={false} value={code} onChange={(e) => setCode(e.target.value)} rows={18} />
          <div className="buttons">
            <button onClick={() => setLive(code)} disabled={code === live}>{code === live ? "This code is checked" : "Run the changed code"}</button>
            <button className="plain" onClick={reset}>Reset code, offer and carts</button>
          </div>
          <h4 ref={repairs}>Repairs</h4>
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
        <p>The code above runs again for each one, over the same carts. A row can go live when no cart goes wrong.</p>
        {options === undefined ? <p>{"Working them out…"}</p> : options === null ? <p>{noOptions}</p> : (
          <div className="scroll">
            <table>
              <thead><tr><th>Off</th><th>Order codes</th><th>Subscribers</th><th>Can go live</th><th>{settings.floor === 0 ? "At a loss" : "Below your floor"}</th><th>Get less</th><th>Get more</th><th>Left after costs</th><th>Extra orders to break even</th><th /></tr></thead>
              <tbody>
                {options.map((o) => {
                  const now = o.settings.percentage === settings.percentage && o.settings.includeSubscriptions === settings.includeSubscriptions && o.settings.combinesWith.orderDiscounts === settings.combinesWith.orderDiscounts;
                  const name = `${o.settings.percentage}%, order codes ${o.settings.combinesWith.orderDiscounts ? "combine" : "do not combine"}, subscribers ${o.settings.includeSubscriptions ? "included" : "left out"}`;
                  return (
                    <tr key={name} className={o.ready ? "ready" : ""}>
                      <td data-label="Off">{o.settings.percentage}%</td>
                      <td data-label="Order codes">{o.settings.combinesWith.orderDiscounts ? "combine" : "do not combine"}</td>
                      <td data-label="Subscribers">{o.settings.includeSubscriptions ? "included" : "left out"}</td>
                      <td data-label="Can go live">{o.ready ? <b>Yes</b> : "No"}</td>
                      <td data-label={settings.floor === 0 ? "At a loss" : "Below your floor"}>{o.below}</td><td data-label="Get less than advertised">{o.missed}</td><td data-label="Get more than advertised">{o.extra}</td><td data-label="Left after costs">{dollars(o.launch)}</td>
                      <td data-label="Extra orders to break even">{o.growth === null ? "not possible" : o.growth <= 0 ? "none" : `${(o.growth * 100).toFixed(1)}%`}</td>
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
          <li>The carts are ones you already had. A launch brings new buyers, and this does not guess how many.</li>
          <li>The function runs in QuickJS inside your browser. The store's own limits on instructions and size are not measured.</li>
        </ul>
      </section>

      {away && (
        <div className={`bar ${failed || (!busy && result && !result.ready) ? "no" : busy ? "" : "yes"}`}>
          <span><b>{verdict}</b>{result && !busy && <> {result.below.length} {settings.floor === 0 ? "at a loss" : "below floor"}, {result.missed.length} get less, {result.extra.length} get more</>}</span>
          <button className="plain" onClick={() => answer.current?.scrollIntoView({ behavior: "smooth", block: "center" })}>See the answer</button>
        </div>
      )}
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
        <span className="tag">{TAGS[g.fault]}</span>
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
