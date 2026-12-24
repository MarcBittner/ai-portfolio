import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, getDesk, loadFile, newId, readEmail, readFile, resetStore, runCheck, store, stored, undoLoad } from "./api";
import { count, usd0, verdict } from "./logic";
import { Questions } from "./Questions";
import { Rows } from "./Rows";
import type { Check, Desk, Load, SampleFile, Work } from "./types";

const OWN = "own";
type Works = Record<string, Work>;

const start = (f: SampleFile): Work => ({
  vendor: f.vendor, file_id: f.id, file_name: f.file_name, email: f.email, answers: {}, typed: {}, move_limit: 25, margin_limit: 25,
});

function restore(): { tab: string; works: Works } {
  try {
    const d = JSON.parse(stored("sessionStorage", "desk") ?? "") as { tab: string; works: Works };
    if (typeof d.tab === "string" && d.works && typeof d.works === "object") return d;
  } catch {
    // Nothing saved in this tab yet.
  }
  return { tab: "", works: {} };
}

export function App() {
  const [saved] = useState(restore);
  const [desk, setDesk] = useState<Desk | null>(null);
  const [tab, setTab] = useState(saved.tab);
  const [works, setWorks] = useState<Works>(saved.works);
  const [check, setCheck] = useState<{ tab: string; data: Check } | null>(null);
  const [checking, setChecking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [reading, setReading] = useState(false);
  const [problem, setProblem] = useState("");
  const [notice, setNotice] = useState("");
  const [round, setRound] = useState(0);
  const loadKey = useRef<{ of: string; key: string }>({ of: "", key: "" });

  const work = works[tab];
  const vendor = desk?.vendors.find((v) => v.key === work?.vendor);

  const refresh = useCallback(async () => {
    const d = await getDesk();
    setDesk(d);
    // The demo sleeps when nobody looks. A version lower than one this browser has seen means it started afresh.
    const seen = JSON.parse(stored("localStorage", "versions") ?? "{}") as Record<string, number>;
    if (d.vendors.some((v) => v.version < (seen[v.key] ?? 0)))
      setNotice("The demo was restarted since your last visit, so the store has its first prices again.");
    store("localStorage", "versions", JSON.stringify(Object.fromEntries(d.vendors.map((v) => [v.key, v.version]))));
    return d;
  }, []);

  useEffect(() => {
    setProblem("");
    refresh()
      .then((d) => {
        setWorks((w) => ({ ...Object.fromEntries(d.files.map((f) => [f.id, start(f)])), ...w }));
        setTab((t) => (t === OWN || d.files.some((f) => f.id === t) ? t : d.files[0]!.id));
      })
      .catch((e: Error) => setProblem(e.message));
  }, [refresh, round]);

  // The browser's Back button goes to the file looked at before, not out of the desk.
  useEffect(() => {
    if (!desk) return;
    const back = () => {
      const to = location.hash.slice(1);
      show(to === OWN || desk.files.some((f) => f.id === to) ? to : desk.files[0]!.id);
    };
    window.addEventListener("popstate", back);
    return () => window.removeEventListener("popstate", back);
  }, [desk]);

  useEffect(() => {
    if (tab) store("sessionStorage", "desk", JSON.stringify({ tab, works }));
  }, [tab, works]);

  useEffect(() => {
    if (!work) return;
    const stop = new AbortController();
    setChecking(true);
    const wait = setTimeout(() => {
      runCheck(work, stop.signal)
        .then((data) => { setCheck({ tab, data }); setProblem(""); })
        .catch((e: Error) => {
          if (stop.signal.aborted) return;
          setCheck(null);
          setProblem(e.message);
        })
        .finally(() => { if (!stop.signal.aborted) setChecking(false); });
    }, 30);
    return () => { clearTimeout(wait); stop.abort(); };
  }, [work, tab, round]);

  const change = (part: Partial<Work>) => { setNotice(""); setWorks((w) => ({ ...w, [tab]: { ...w[tab]!, ...part } })); };
  const go = (to: string) => { if (to !== tab) history.pushState(null, "", `#${to}`); show(to); };
  const show = (to: string) => { setTab(to); setNotice(""); setProblem(""); window.scrollTo({ top: 0 }); };

  async function act(what: () => Promise<string>) {
    setBusy(true);
    setNotice("");
    setProblem("");
    try {
      setNotice(await what());
    } catch (e) {
      setProblem((e as Error).message);
      if (e instanceof ApiError && e.status !== 409) return;
    } finally {
      await refresh().catch(() => undefined);
      setBusy(false);
      setRound((r) => r + 1);
    }
  }

  const load = (data: Check) => act(async () => {
    const of = `${tab}/${data.version}`;
    if (loadKey.current.of !== of) loadKey.current = { of, key: newId() };
    await loadFile(work!, data.version, loadKey.current.key);
    window.scrollTo({ top: 0 });
    return "";
  });

  const email = async (text: string) => {
    if (!work) return;
    setReading(true);
    const at = tab;
    try {
      const r = await readEmail(work.vendor, text);
      setWorks((w) => (w[at] ? { ...w, [at]: { ...w[at], email: text, reading: r, answers: { ...w[at].answers, missing: undefined } } } : w));
    } catch (e) {
      setProblem((e as Error).message);
    } finally {
      setReading(false);
    }
  };

  const data = check?.tab === tab ? check.data : null;
  return (
    <>
      <header>
        <div>
          <h1>Vendor price file desk</h1>
          <p>For whoever loads vendor price lists into a furniture store: see what changed in this month's file before it changes your prices.</p>
        </div>
        <button disabled={busy || !desk} onClick={() => act(async () => {
          await resetStore();
          store("localStorage", "versions", "{}");
          setWorks(Object.fromEntries(desk!.files.map((f) => [f.id, start(f)])));
          setTab(desk!.files[0]!.id);
          history.replaceState(null, "", "/");
          return "The sample store is back to its first state.";
        })}>Reset sample data</button>
      </header>
      <nav aria-label="Price files">
        {desk?.files.map((f) => {
          const done = desk.vendors.some((v) => v.last_load?.file_id === f.id);
          return (
            <button key={f.id} aria-current={tab === f.id ? "page" : undefined} onClick={() => go(f.id)}>
              {f.label}{done && <small>loaded</small>}
            </button>
          );
        })}
        {desk && <button aria-current={tab === OWN ? "page" : undefined} onClick={() => go(OWN)}>Check your own file</button>}
      </nav>
      <main aria-busy={checking || busy || !desk || (!!work && !data && !problem)}>
        {notice && <p className="notice" role="status">{notice}</p>}
        {problem && (
          <p className="notice error" role="alert">{problem} <button onClick={() => setRound((r) => r + 1)}>Try again</button></p>
        )}
        {tab === OWN && desk && (
          <OwnFile desk={desk} work={work} onReady={(w) => { setNotice(""); setWorks((all) => ({ ...all, [OWN]: w })); }}
            onClear={() => { setCheck(null); setProblem(""); setWorks(({ [OWN]: _, ...rest }) => rest); }} />
        )}
        {!desk && !problem && <p className="notice">Opening the store...</p>}
        {data && work && vendor && (
          <div className={checking ? "stale" : ""}>
            <Verdict data={data} work={work} vendor={vendor.name} last={vendor.last_load} earlier={vendor.loaded.slice(0, -1).includes(work.file_name)} busy={busy || checking}
              onLoad={() => load(data)} onUndo={(l) => act(async () => { await undoLoad(l.vendor, l.id); return "Undone. Every product has the cost, MAP and price it had before."; })}
              onNext={work.file_id === "rugs-october" ? () => go("rugs-november") : undefined} />
            <Questions key={tab} check={data} work={work} busy={busy || checking} reading={reading} onAnswer={(answers) => change({ answers })} onEmail={email} />
            <Limits key={`${tab}limits`} work={work} onChange={change} />
            <Rows key={`${tab}rows`} check={data} typed={work.typed} onType={(sku, cost) => {
              const { [sku]: _, ...rest } = work.typed;
              change({ typed: cost === null ? rest : { ...rest, [sku]: cost } });
            }} />
            {data.ask_vendor && <AskVendor text={data.ask_vendor} />}
            <How data={data} work={work} vendor={vendor.name} skus={vendor.skus} />
          </div>
        )}
        {desk && work && !data && !problem && <p className="notice">Checking the file...</p>}
      </main>
      <footer>The vendors, products, prices and sales are invented. This browser has its own copy of the store. <a href="/api/openapi.json">API description</a></footer>
    </>
  );
}

function Verdict({ data, work, vendor, last, earlier, busy, onLoad, onUndo, onNext }: {
  data: Check; work: Work; vendor: string; last: Load | null; earlier: boolean; busy: boolean; onLoad: () => void; onUndo: (l: Load) => void; onNext?: () => void;
}) {
  const s = data.summary;
  const loaded = last && last.file_id === (work.file_id ?? "") && last.file_name === work.file_name && !s.writes ? last : null;
  const v = loaded
    ? { tone: "done", title: "Loaded", text: `${count(loaded.costs, "cost")} and ${count(loaded.prices, "price")} changed, ${count(loaded.stopped, "SKU")} stopped. ${count(loaded.held, "held row")} kept last month's price.` }
    : verdict(data, vendor);
  const cost = data.questions.find((q) => q.id === "cost");
  const against = cost?.id === "cost" && cost.by === "you" && cost.answer !== cost.recommended ? cost : null;
  const gap = against?.columns.find((c) => c.name === against.recommended)?.sales30_gap;
  const gain = Number(s.margin30_loaded) - Number(s.margin30_waiting);
  return (
    <section className={`card verdict ${v.tone}`} aria-label="Verdict">
      <p className="file">{work.file_name}</p>
      <h2>{v.title}</h2>
      <p>{v.text}</p>
      {against && (
        <p className="warn">You chose {against.answer}. The file points to {against.recommended}.
          {gap && Number(gap) !== 0 ? ` If that is right, 30 days of sales come out ${usd0(Math.abs(Number(gap)))} ${Number(gap) > 0 ? "too low" : "too high"}.` : ""}</p>
      )}
      {earlier && !loaded && s.writes > 0 && (
        <p className="warn">You loaded this file before, and a newer load came after it. Loading it again puts older costs back.</p>
      )}
      {!loaded && (
        <dl>
          <div><dt>Prices up</dt><dd>{s.up}</dd></div>
          <div><dt>Prices down</dt><dd>{s.down}</dd></div>
          <div><dt>Cost only</dt><dd>{s.cost_only}</dd></div>
          <div><dt>Held</dt><dd>{s.held}</dd></div>
          <div><dt>Stop selling</dt><dd>{s.stop}</dd></div>
        </dl>
      )}
      {!data.ready && <p className="quiet">Open questions are counted with the suggested answer. Another answer changes these numbers.</p>}
      <div className="row">
        {loaded ? (
          <>
            <button disabled={busy} onClick={() => onUndo(loaded)}>Undo this load</button>
            {onNext && <button className="primary" onClick={onNext}>Check the November file</button>}
          </>
        ) : data.ready ? (
          <button className="primary" disabled={busy || !s.writes} onClick={onLoad}>Load {count(s.writes, "change")}</button>
        ) : (
          <>
            <button className="primary" onClick={() => document.querySelector(".question.current")?.scrollIntoView({ behavior: "smooth" })}>
              Go to question {data.questions.findIndex((q) => q.open) + 1}
            </button>
            <span className="quiet">Nothing can be loaded until the questions are answered.</span>
          </>
        )}
      </div>
      {!loaded && data.ready && s.writes > 0 && gain !== 0 && (
        <p className="quiet">At last month's sales, the new prices earn {usd0(Math.abs(gain))} {gain > 0 ? "more" : "less"} in 30 days than today's prices would at the new costs.</p>
      )}
    </section>
  );
}

function Limits({ work, onChange }: { work: Work; onChange: (w: Partial<Work>) => void }) {
  return (
    <section className="card limits" aria-label="Limits">
      <h2>Limits</h2>
      <NumberField label="Hold a cost that is this far from the file's usual change" min={1} max={500} value={work.move_limit} onValue={(move_limit) => onChange({ move_limit })} />
      <NumberField label="Hold a new price that leaves less margin than" min={0} max={95} value={work.margin_limit} onValue={(margin_limit) => onChange({ margin_limit })} />
    </section>
  );
}

function NumberField({ label, min, max, value, onValue }: { label: string; min: number; max: number; value: number; onValue: (n: number) => void }) {
  const [text, setText] = useState(String(value));
  const n = Number(text);
  const good = text.trim() !== "" && n >= min && n <= max;
  useEffect(() => {
    if (!good || n === value) return;
    const wait = setTimeout(() => onValue(n), 350);
    return () => clearTimeout(wait);
  });
  return (
    <label>
      {label}
      <span><input type="number" min={min} max={max} value={text} aria-invalid={!good} onChange={(e) => setText(e.target.value)} /> %</span>
      {!good && <small className="bad">Between {min} and {max}. {value}% stays in use.</small>}
    </label>
  );
}

function AskVendor({ text }: { text: string }) {
  const [state, setState] = useState("");
  const box = useRef<HTMLTextAreaElement>(null);
  return (
    <section className="card" aria-label="Questions for the vendor">
      <h2>Questions for the vendor</h2>
      <p className="quiet">Written from the held and missing rows. Nothing is sent.</p>
      <textarea ref={box} readOnly rows={Math.min(14, text.split("\n").length + 1)} value={text} />
      <div className="row">
        <button onClick={async () => {
          try {
            await navigator.clipboard.writeText(text);
            setState("Copied.");
          } catch {
            box.current?.select();
            setState("This browser does not allow copying. The text is selected.");
          }
        }}>Copy the questions</button>
        <span role="status">{state}</span>
      </div>
    </section>
  );
}

function How({ data, work, vendor, skus }: { data: Check; work: Work; vendor: string; skus: number }) {
  return (
    <details className="card">
      <summary>How the file was read</summary>
      <ul>
        <li>The headers are in row {data.header_line}. {data.sku_column} holds the SKU, because it matches the most of {vendor}'s {skus} SKUs.</li>
        <li>{data.carton_column ? `${data.carton_column} holds the carton quantity.` : "No column holds a carton quantity, so each cost is taken as the cost of one."}</li>
        <li>{data.map_column ? `${data.map_column} holds the MAP, read as the price of one. A blank keeps last month's MAP.` : "No column holds a MAP, so last month's MAP stays."}</li>
        <li>The usual cost change in this file is {((Number(data.typical) - 1) * 100).toFixed(1)}%. A cost more than {work.move_limit}% away from that is held.</li>
        <li>A SKU that a spreadsheet turned into a number is repaired only when one of our SKUs fits.</li>
      </ul>
    </details>
  );
}

function OwnFile({ desk, work, onReady, onClear }: { desk: Desk; work: Work | undefined; onReady: (w: Work) => void; onClear: () => void }) {
  const [vendor, setVendor] = useState(work?.vendor ?? desk.vendors[0]!.key);
  const [text, setText] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  if (work)
    return <p className="notice">You are checking {work.file_name}. <button onClick={onClear}>Choose another file</button></p>;
  const sample = desk.files.find((f) => f.vendor === vendor);
  const submit = async () => {
    setBusy(true);
    setError("");
    try {
      const r = await readFile(file ?? text);
      onReady({ vendor, file_name: r.name, grid: r.grid, email: "", answers: {}, typed: {}, move_limit: 25, margin_limit: 25 });
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <form className="card own" onSubmit={(e) => { e.preventDefault(); void submit(); }}>
      <h2>Check your own file</h2>
      <p>Take a sample list, break it in a spreadsheet, and bring it back. Your rows are checked against this vendor's catalogue. The server does not keep the file.</p>
      <label>Vendor
        <select value={vendor} onChange={(e) => setVendor(e.target.value)}>
          {desk.vendors.map((v) => <option key={v.key} value={v.key}>{v.name}, {v.skus} SKUs</option>)}
        </select>
      </label>
      {sample && <p><a href={`/api/files/${sample.id}/download`}>Download {sample.file_name}</a></p>}
      <label>File, .csv or .xlsx, up to 5,000 rows
        <input type="file" accept=".csv,.tsv,.txt,.xlsx" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
      </label>
      <label>Or paste rows, with the header row
        <textarea rows={5} value={text} disabled={!!file} onChange={(e) => setText(e.target.value)} placeholder={"SKU\tWholesale\nOL11-BR\t70.00"} />
      </label>
      {error && <p className="bad" role="alert">{error}</p>}
      <button className="primary" disabled={busy || (!file && !text.trim())}>{busy ? "Reading..." : "Check this file"}</button>
    </form>
  );
}
