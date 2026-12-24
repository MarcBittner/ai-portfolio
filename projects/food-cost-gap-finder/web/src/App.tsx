import { useEffect, useMemo, useRef, useState } from "react";
import {
  amount, applyAll, day, signed, DEFAULTS, diagnose, ledger, money, papers, portionText, preview, summary, tidy, unmapped, visits,
  type Claim, type Finding, type Ledger, type Patch, type Settings,
} from "./engine";
import { FilesView } from "./FilesView";
import { SAMPLE } from "./sample";
import { VisitView } from "./VisitView";
import { readWeek, type Files, type Week } from "./week";

export type Applied = { title: string; basis: "paper" | "note" | "store"; patch: Patch; note?: string; claim?: string };
type Reading = { reader: "model" | "rules"; label: string; reason: string; claims: Claim[]; refused: { note: string; quote: string; why: string }[] };
type Saved = { files: Files | null; applied: Applied[]; reading: Reading | null; settings: Settings };
type Tab = "week" | "visits" | "files";
type Cell = { store: string; item: string };
const TABS: { id: Tab; label: string }[] = [{ id: "week", label: "The week" }, { id: "visits", label: "Visit sheet" }, { id: "files", label: "The files" }];

const tabFromAddress = (): Tab => TABS.find((t) => location.hash === `#/${t.id}`)?.id ?? "week";

const KEY = "food-cost-gap-finder/1";
const EMPTY: Saved = { files: null, applied: [], reading: null, settings: DEFAULTS };
function load(): Saved {
  try {
    const s = { ...EMPTY, ...JSON.parse(localStorage.getItem(KEY) ?? "{}") } as Saved;
    if (s.files && !readWeek(s.files).week) return EMPTY;
    return s;
  } catch {
    return EMPTY;
  }
}

export const VERDICT = {
  paperwork: { tag: "paperwork", name: "Bad paperwork" }, ask: { tag: "ask", name: "Ask the store" },
  real: { tag: "unexplained", name: "Unexplained" }, ok: { tag: "", name: "In line" },
};
const key = (p: Patch) => JSON.stringify(p);

export function App() {
  const [saved, setSaved] = useState<Saved>(load);
  const [tab, setTab] = useState<Tab>(tabFromAddress);
  const [cell, setCell] = useState<Cell | null>(null);
  const [testing, setTesting] = useState<{ patch: Patch; title: string; basis: Applied["basis"]; note?: string; claim?: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [said, setSaid] = useState("");
  const { files, applied, reading, settings } = saved;
  const loads = useRef(0); // goes up when other files are loaded, so that a late answer about the old notes is dropped
  const shown = useRef<Tab>(tab);
  const openTab = (t: Tab) => { shown.current = t; if (tabFromAddress() !== t) location.hash = `/${t}`; setTab(t); };
  useEffect(() => {
    const back = () => {
      if (tabFromAddress() === shown.current) return;
      setTab((shown.current = tabFromAddress())); setSaid("");
    };
    window.addEventListener("hashchange", back);
    return () => window.removeEventListener("hashchange", back);
  }, []);
  const change = (part: Partial<Saved>) => setSaved((s) => ({ ...s, ...part }));
  useEffect(() => { try { localStorage.setItem(KEY, JSON.stringify(saved)); } catch { /* private window or full storage: the page still works */ } }, [saved]);

  const raw = useMemo(() => readWeek(files ?? SAMPLE).week!, [files]);
  const week = useMemo(() => applyAll(raw, applied.map((a) => a.patch)), [raw, applied]);
  const claims = useMemo(() => (reading?.claims ?? []).filter((c) => !applied.some((a) => a.claim === JSON.stringify(c))), [reading, applied]);
  const findings = useMemo(() => diagnose(week, settings, claims), [week, settings, claims]);
  const atStart = useMemo(() => summary(diagnose(raw, settings, [])).missing, [raw, settings]);
  const totals = summary(findings);
  const open = findings.filter((f) => f.verdict !== "ok");
  const biggest = [...open].sort((a, b) => Math.abs(b.dollars) - Math.abs(a.dollars))[0];
  const firstBeef = !files && !applied.length ? findings.find((f) => f.store === "Harbor St" && f.item === "Ground beef") : undefined;
  const picked = (cell && findings.find((f) => f.store === cell.store && f.item === cell.item)) || firstBeef || biggest || findings[0];
  const proven = useMemo(() => {
    const all = [...papers(week).map((p) => ({ ...p })), ...findings.flatMap((f) => f.docs.filter((d) => d.basis === "note"))];
    return [...new Map(all.map((p) => [key(p.patch), p])).values()];
  }, [week, findings]);

  const show = (t: Tab) => { openTab(t); setSaid(""); window.scrollTo(0, 0); };
  const pick = (c: Cell) => {
    setCell(c); setSaid(""); setTesting(null); openTab("week");
    if (window.innerWidth < 1000) requestAnimationFrame(() => document.getElementById("why")?.scrollIntoView({ behavior: "smooth" }));
  };
  const make = (a: Applied) => {
    if (applied.some((x) => key(x.patch) === key(a.patch))) return;
    if (picked) setCell({ store: picked.store, item: picked.item });
    change({ applied: [...applied, a] });
    setTesting(null);
    setSaid(`Correction made: ${a.title}.`);
    window.scrollTo({ top: 0, behavior: "smooth" });
  };
  const makeAll = () => {
    let w = week;
    const done: Applied[] = [], held: string[] = [];
    for (const p of proven) {
      if (preview(w, p.patch, settings).blocked) { held.push(p.title); continue; }
      w = applyAll(w, [p.patch]);
      done.push({ title: p.title, basis: p.basis, patch: p.patch, note: p.note, claim: p.claim });
    }
    change({ applied: [...applied, ...done] });
    setTesting(null);
    setSaid(`${done.length} correction${done.length === 1 ? "" : "s"} made.${held.length ? ` Held back, because it would open a gap elsewhere: ${held.join("; ")}.` : ""}`);
    window.scrollTo({ top: 0, behavior: "smooth" });
  };
  const reset = () => {
    if (files && !window.confirm("This removes your own files and corrections from this browser. Go back to the sample week?")) return;
    loads.current++; setBusy(false); setSaved(EMPTY); setCell(null); setTesting(null); openTab("week"); setSaid("The sample week is back as it was loaded.");
  };
  const readNotes = async () => {
    const mine = loads.current;
    setBusy(true); setSaid("");
    try {
      const r = await fetch("/api/read-notes", {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ notes: raw.notes.map(({ note, store, text }) => ({ note, store, text })), items: raw.items.map(({ item, unit, other_names }) => ({ item, unit, other_names })), stores: raw.stores.map((s) => s.store) }),
      });
      const d = await r.json();
      if (mine !== loads.current) return;
      if (!r.ok) throw new Error(String(d.detail));
      change({ reading: d as Reading });
    } catch (e) {
      if (mine === loads.current) setSaid(`The notes could not be read${e instanceof Error && !/fetch|JSON/i.test(e.message) ? `: ${e.message}` : ". The server did not answer. Try again in a moment."}`);
    } finally { if (mine === loads.current) setBusy(false); }
  };

  const wings = !files && findings.find((f) => f.store === "Elm Ave" && f.item === "Chicken wings");
  const onWings = picked === wings;
  const showWings = { name: "Show the wings at Elm Ave", run: () => pick({ store: "Elm Ave", item: "Chicken wings" }) };
  type Guide = { n: number; text: string; go?: { name: string; run: () => void } };
  const beef = proven.find((p) => p.patch.kind === "pack");
  const guide: Guide | null = files ? null
    : beef && testing?.patch.kind === "pack" ? (testing.patch.warehouse === "all"
      ? { n: 1, text: "The fix helps three stores and breaks others. In the panel, choose North warehouse stores instead." }
      : { n: 1, text: "Compare the results, then press Make this correction when it is safe and not too narrow." })
    : beef ? { n: 1, text: "Ground beef is short in five stores. An invoice points to a smaller case. Is one fix safe for every store?", go: { name: "Check the beef fix", run: () => {
      pick({ store: "Harbor St", item: "Ground beef" });
      setTesting({ patch: { ...beef.patch, warehouse: "all" } as Patch, title: beef.title, basis: beef.basis });
    } } }
    : wings && wings.verdict !== "ok" && !reading ? { n: 2, text: onWings ? "Two explanations fit these wings. Press Read the store notes." : "Two explanations fit the missing wings at Elm Ave. The managers' notes may settle it.", go: onWings ? undefined : showWings }
    : wings && wings.verdict !== "ok" && !wings.docs.length ? { n: 3, text: "The notes did not settle the wings, so they stay a question for the store.",
      go: proven.length ? { name: "Make the others too", run: makeAll } : { name: "Open the visit sheet", run: () => show("visits") } }
    : wings && wings.verdict !== "ok" ? { n: 3, text: onWings ? "One note fits the numbers of both stores. See what it changes, then make the correction." : "A note about the wings fits the numbers of both stores.", go: onWings ? undefined : showWings }
    : proven.length ? { n: 4, text: `${proven.length} other corrections are proven and can be made together.`, go: { name: "Make the others too", run: makeAll } }
    : { n: 5, text: "Only open questions and unexplained losses are left. See which stores to visit.", go: { name: "Open the visit sheet", run: () => show("visits") } };

  return (
    <>
      <header>
        <div className="brand"><h1>Food cost gap finder</h1><p>For whoever checks food cost across a restaurant group: which missing food is bad paperwork, and which nobody has explained</p></div>
        <nav aria-label="Views">
          {TABS.map(({ id, label }) => (
            <button key={id} className="tab" aria-current={tab === id ? "page" : undefined} onClick={() => show(id)}>{label}</button>
          ))}
          <button className="plain" onClick={reset}>Reset sample data</button>
        </nav>
      </header>
      <main>
        <p className="live" role="status">{said}</p>
        {tab === "week" && picked && (
          <>
            <Headline t={totals} start={atStart} week={raw} own={!!files} />
            {guide && (
              <p className="guide"><b>Step {guide.n} of 5</b><span>{guide.text}</span>
                {guide.go && <button onClick={guide.go.run}>{guide.go.name}</button>}
              </p>
            )}
            <div className="desk">
              <section className="left">
                <Grid week={week} findings={findings} picked={picked} onPick={pick} />
                <div className="under">
                  <label>Ignore a gap under <NumberBox value={settings.pct} max={50} label="Percent of recipe use" onChange={(pct) => change({ settings: { ...settings, pct } })} /> % of recipe use, or under $<NumberBox value={settings.floor} max={10000} label="Dollars" onChange={(floor) => change({ settings: { ...settings, floor } })} /></label>
                  {proven.length > 0 && <button onClick={makeAll}>Make all {proven.length} proven correction{proven.length > 1 ? "s" : ""}</button>}
                </div>
                {unmapped(week).length > 0 && <p className="warn">No recipe and no similar name: {unmapped(week).join(", ")}. Their food counts as missing until they get a recipe in The files.</p>}
                <Corrections applied={applied} onUndo={(i) => { change({ applied: applied.filter((_, j) => j !== i) }); setTesting(null); setSaid("Correction undone."); }} />
                <Notes week={raw} reading={reading} findings={findings} applied={applied} busy={busy} onRead={readNotes} />
              </section>
              <section className="right" id="why">
                <Why f={picked} l={ledger(week, picked.store, picked.item)} week={week} settings={settings} testing={testing} read={!!reading} busy={busy}
                  onTest={setTesting} onMake={make} onRead={readNotes} />
              </section>
            </div>
          </>
        )}
        {tab === "visits" && <VisitView visits={visits(findings)} proven={proven.length} notesRead={!!reading || !raw.notes.length} onPick={pick} />}
        {tab === "files" && <FilesView files={files ?? SAMPLE} own={!!files} onUse={(f) => { loads.current++; setBusy(false); setSaved({ ...EMPTY, files: f, settings }); setCell(null); setTesting(null); openTab("week"); window.scrollTo(0, 0); setSaid("Your files are in use. They stay in this browser."); }} />}
      </main>
      <footer>{!files && "Stores, prices and notes are invented. "}Corrections change a copy in this browser. The loaded files stay as they are.</footer>
    </>
  );
}

function NumberBox({ value, max, label, onChange }: { value: number; max: number; label: string; onChange: (n: number) => void }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const n = Number(text), good = text.trim() !== "" && Number.isFinite(n) && n >= 0 && n <= max;
  return <input aria-label={label} aria-invalid={!good} title={good ? undefined : `A number from 0 to ${max}`} inputMode="decimal" size={3} value={text}
    onChange={(e) => { setText(e.target.value); const v = Number(e.target.value); if (e.target.value.trim() !== "" && Number.isFinite(v) && v >= 0 && v <= max) onChange(v); }}
    onBlur={() => { if (!good) setText(String(value)); }} />;
}

function Headline({ t, start, week, own }: { t: ReturnType<typeof summary>; start: number; week: Week; own: boolean }) {
  const dates = week.invoices.map((v) => v.date).sort();
  const parts = [["paperwork", t.paperwork, "is bad paperwork"], ["ask", t.ask, "needs an answer from a store"], ["real", t.real, "has no explanation yet"]] as const;
  return (
    <section className="headline">
      <p className="when">{own ? "Your week" : "Sample week, 7 to 13 December 2026"}: {week.stores.length} store{week.stores.length === 1 ? "" : "s"}, {week.items.length} item{week.items.length === 1 ? "" : "s"}{own && dates.length ? `, deliveries from ${day(dates[0])} to ${day(dates.at(-1)!)}` : ""}</p>
      <h2>{t.missing > 0.5 ? <>{money(t.missing)} of food is missing against recipes.</> : "No food is missing against recipes."}</h2>
      {t.missing > 0.5 && (
        <>
          <div className="bar" aria-hidden="true">{parts.map(([k, v]) => v > 0.5 && <i key={k} className={k} style={{ flexGrow: v }} />)}</div>
          <ul>{parts.map(([k, v, text]) => <li key={k} className={k}><b>{money(v)}</b> {text}</li>)}</ul>
        </>
      )}
      <p className="small">{start - t.missing > 0.5 && <>It was {money(start)} when the week was loaded. </>}{t.tooMuch > 0.5 && <>Other counts show {money(t.tooMuch)} more food than possible. That is not set off against what is missing.</>}</p>
    </section>
  );
}

function Grid({ week, findings, picked, onPick }: { week: Week; findings: Finding[]; picked: Finding; onPick: (c: Cell) => void }) {
  const by = new Map(findings.map((f) => [`${f.store}|${f.item}`, f]));
  return (
    <>
    <p className="caption" id="grid-text">What the counts say was used, against what the recipes needed. Press a cell to see why.<span className="narrow"> Slide the table sideways for all {week.stores.length} stores.</span></p>
    <div className="scroll">
      <table className="grid" aria-describedby="grid-text">
        <thead><tr><th scope="col">Item</th>{week.stores.map((s) => <th scope="col" key={s.store}>{s.store}<small>{s.warehouse} warehouse</small></th>)}</tr></thead>
        <tbody>
          {week.items.map(({ item }) => (
            <tr key={item}><th scope="row">{item}</th>
              {week.stores.map(({ store }) => {
                const f = by.get(`${store}|${item}`);
                if (!f) return <td key={store}><span className="none">no count</span></td>;
                const on = f === picked;
                return (
                  <td key={store}><button className={`cell ${f.verdict}`} aria-pressed={on} onClick={() => onPick({ store, item })}
                    aria-label={`${item}, ${store}: ${f.verdict === "ok" ? "in line" : `${signed(f.gap, f.unit)}, ${money(Math.abs(f.dollars))}, ${VERDICT[f.verdict].name}`}`}>
                    {f.verdict === "ok" ? <span>in line</span> : <><b>{f.hidden ? "hidden" : money(Math.abs(f.dollars))}</b><span>{f.hidden ? `${amount(Math.abs(f.remaining), f.unit)}` : signed(f.gap, f.unit)}</span><em>{VERDICT[f.verdict].tag}</em></>}
                  </button></td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
    </>
  );
}

type Testing = { patch: Patch; title: string; basis: Applied["basis"]; note?: string; claim?: string };
function Why(p: { f: Finding; l: Ledger; week: Week; settings: Settings; testing: Testing | null; read: boolean; busy: boolean; onTest: (t: Testing | null) => void; onMake: (a: Applied) => void; onRead: () => void }) {
  const { f, l, week, testing } = p;
  const test = (t: Testing) => p.onTest({ ...t, patch: t.patch.kind === "pack" ? { ...t.patch, warehouse: "all" } : t.patch });
  const panel = testing && <Test week={week} t={testing} home={f} settings={p.settings} onChange={p.onTest} onMake={p.onMake} />;
  const isOpen = (patch: Patch) => testing && (testing.patch.kind === "pack" && patch.kind === "pack" ? testing.patch.code === patch.code && testing.patch.units === patch.units : key(testing.patch) === key(patch));
  return (
    <>
      <div className={`verdict ${f.verdict}`}>
        <h3>{f.item} at {f.store}</h3>
        <p className="big">{f.verdict === "ok" ? "In line with recipes" : f.hidden ? "The gap looks fine, but two errors cancel out" : <>{signed(f.gap, f.unit)}, {money(Math.abs(f.dollars))}</>}</p>
        {f.verdict !== "ok" && <p>{f.verdict === "paperwork" ? "Bad paperwork explains it. What is left is under your limit." : f.verdict === "ask"
          ? f.questions.length > 1 ? `${f.questions.length} explanations fit. The numbers cannot tell them apart, so nobody should guess.` : f.questions.length ? "One explanation fits, but no paper proves it." : "The papers do not explain it. A new count will."
          : `${amount(f.remaining, f.unit)} (${money(f.remainingDollars)}) is missing and no paper explains it.`}</p>}
        {f.verdict === "ok" && f.gap !== 0 && <p>The count is off by {amount(Math.abs(f.gap), f.unit)} ({money(Math.abs(f.dollars))}), which is under your limit.</p>}
      </div>

      {f.docs.map((d) => (
        <article key={key(d.patch)} className="proof">
          <h4>{d.title}</h4>
          <ul>{d.evidence.map((e) => <li key={e}>{e}</li>)}</ul>
          {!isOpen(d.patch) ? <button className="go" onClick={() => test({ patch: d.patch, title: d.title, basis: d.basis, note: d.note, claim: d.claim })}>{d.patch.kind === "pack" ? "Check this fix in every store" : "See what this correction changes"}</button> : panel}
        </article>
      ))}
      {f.docs.length > 0 && f.verdict !== "paperwork" && f.verdict !== "ok" && <p className="then">With {f.docs.length > 1 ? "these errors" : "this error"} fixed, {signed(f.remaining, f.unit)} is left.</p>}

      {f.questions.map((q) => (
        <article key={key(q.patch)} className="question">
          <h4>{q.title}</h4>
          <p>{q.ask}</p>
          <p className="small">If yes, the gap goes to {q.remaining === 0 ? "zero" : signed(q.remaining, f.unit)}.</p>
          {!isOpen(q.patch) ? <button onClick={() => test({ patch: q.patch, title: q.title, basis: "store" })}>The store said yes</button> : panel}
        </article>
      ))}
      {(f.verdict === "ask" || f.verdict === "real") && !p.read && week.notes.length > 0 && <button className="go" disabled={p.busy} onClick={p.onRead}>{p.busy ? "Reading the notes..." : "Read the store notes"}</button>}
      {f.verdict === "real" && f.portion && <p className="portion"><b>What to check.</b>{portionText(f)}</p>}

      <Ticket f={f} l={l} />
      {f.ruledOut.length > 0 && <details open={f.verdict === "real"}><summary>Tried and ruled out</summary><ul>{f.ruledOut.map((r) => <li key={r}>{r}</li>)}</ul></details>}
    </>
  );
}

const EFFECT = { closes: "gap closes", smaller: "gap gets smaller", same: "still in line", missed: "same error, not fixed", "still open": "still open", opens: "opens a new gap" };
function Test({ week, t, home, settings, onChange, onMake }: { week: Week; t: Testing; home: Finding; settings: Settings; onChange: (t: Testing | null) => void; onMake: (a: Applied) => void }) {
  const { rows, blocked } = preview(week, t.patch, settings);
  const bad = rows.filter((r) => r.effect === "opens"), missed = rows.filter((r) => r.effect === "missed");
  const p = t.patch;
  const warehouse = week.stores.find((s) => s.store === home.store)!.warehouse;
  const scopes = p.kind === "pack" ? [["all", "Every store"], [warehouse, `${warehouse} warehouse stores`], [`store:${home.store}`, `Only ${home.store}`]] : [];
  return (
    <div className="test">
      {p.kind === "pack" && (
        <fieldset><legend>Use {tidy(p.units)} {home.unit} a case from {day(p.from)} for</legend>
          {scopes.map(([id, name]) => <label key={id}><input type="radio" name="scope" checked={p.warehouse === id} onChange={() => onChange({ ...t, patch: { ...p, warehouse: id } })} />{name}</label>)}
        </fieldset>
      )}
      <div className="scroll"><table className="effects">
        <thead><tr><th>Store</th><th>{p.kind === "pack" ? "Gap now" : "Item, gap now"}</th><th>After</th><th>Result</th></tr></thead>
        <tbody>{rows.map((r) => <tr key={r.store + r.item} className={r.effect.replace(" ", "-")}>
          <td>{r.store}</td><td>{p.kind === "pack" ? "" : `${r.item}, `}{signed(r.before, r.unit)}</td><td>{signed(r.after, r.unit)}</td><td><b>{r.effect === "same" && Math.abs(r.before) > 0 && r.before === r.after ? "not changed" : EFFECT[r.effect]}</b></td></tr>)}</tbody>
      </table></div>
      {blocked ? <p className="stop"><b>Not safe.</b> This would open a new gap at {bad.map((r) => r.store).join(", ")}. {p.kind === "pack" ? "Those stores still get the old case. Choose fewer stores." : "Fix the other errors there first."}</p>
        : missed.length ? <p className="stop soft"><b>Too narrow.</b> {missed.map((r) => r.store).join(" and ")} {missed.length > 1 ? "have" : "has"} the same error and would keep it.</p>
        : bad.length ? <p className="stop soft"><b>Right, but look again.</b> The error was hiding another gap at {bad.map((r) => `${r.store} (${r.item.toLowerCase()})`).join(", ")}. It shows after this correction.</p>
        : <p className="safe"><b>Safe to make.</b> No store gets a new gap.</p>}
      <div className="row">
        <button className="go" disabled={blocked} onClick={() => onMake({ title: p.kind === "pack" ? `${t.title}, ${scopes.find(([id]) => id === p.warehouse)![1].replace(/^(Every|Only)/, (c) => c.toLowerCase())}` : t.title, basis: t.basis, patch: p, note: t.note, claim: t.claim })}>Make this correction</button>
        <button onClick={() => onChange(null)}>Close</button>
      </div>
    </div>
  );
}

function Ticket({ f, l }: { f: Finding; l: Ledger }) {
  const n = (x: number) => tidy(x).toLocaleString("en-US", { minimumFractionDigits: f.unit === "each" ? 0 : 1 });
  const Row = ({ a, b, d, c }: { a: string; b: string; d?: string; c?: string }) => <tr className={c}><td>{a}{d && <small>{d}</small>}</td><td>{b}</td></tr>;
  return (
    <div className="ticket">
      <h4>How the gap is worked out <span>in {f.unit}</span></h4>
      <table><tbody>
        <Row a="Opening count" d={l.openingText} b={n(l.opening)} />
        {l.deliveries.map((x, i) => <Row key={i} a={x.label} d={x.detail} b={`+ ${n(x.qty)}`} />)}
        {l.transfers.map((x, i) => <Row key={i} a={x.label} d={x.detail} b={`${x.qty < 0 ? "-" : "+"} ${n(Math.abs(x.qty))}`} />)}
        <Row a="Closing count" d={l.closingText} b={`- ${n(l.closing)}`} />
        <Row c="total" a="Used, by the counts" b={n(l.used)} />
        {l.dishes.map((x, i) => <Row key={i} a={x.label} d={x.detail} b={`- ${n(x.qty)}`} />)}
        {l.wasteLines.map((x, i) => <Row key={i} a={x.label} d={x.detail} b={`- ${n(x.qty)}`} />)}
        <Row c="total" a={l.gap < 0 ? "Too much on the shelf" : "Missing"} b={n(Math.abs(l.gap))} />
      </tbody></table>
    </div>
  );
}

function Corrections({ applied, onUndo }: { applied: Applied[]; onUndo: (i: number) => void }) {
  if (!applied.length) return null;
  const basis = { paper: "proven by papers", note: "a store note and the numbers agree", store: "the store said yes" };
  return (
    <section className="block"><h3>Corrections made</h3>
      <ol className="made">{applied.map((a, i) => <li key={key(a.patch)}><span>{a.title}<small>{basis[a.basis]}</small></span><button onClick={() => onUndo(i)} aria-label={`Undo: ${a.title}`}>Undo</button></li>)}</ol>
    </section>
  );
}

function Notes({ week, reading, findings, applied, busy, onRead }: { week: Week; reading: Reading | null; findings: Finding[]; applied: Applied[]; busy: boolean; onRead: () => void }) {
  if (!week.notes.length) return null;
  const results = findings.flatMap((f) => f.notes);
  const state = (id: string) => {
    if (!reading) return null;
    if (applied.some((a) => a.note === id) && !results.some((x) => x.claim.note === id && x.accepted)) return <b className="used">correction made</b>;
    const r = results.find((x) => x.claim.note === id);
    if (r) return r.accepted ? <b className="used">fits the numbers</b> : <b className="off">does not count: {r.why}</b>;
    const no = reading.refused.find((x) => x.note === id);
    return no ? <b className="off">reader's answer refused: {no.why}</b> : <span>nothing to use</span>;
  };
  return (
    <section className="block"><h3>What the managers wrote</h3>
      <div className="row"><button disabled={busy} onClick={onRead}>{busy ? "Reading the notes..." : reading ? "Read the store notes again" : "Read the store notes"}</button>
        {reading && <span className="reader">{reading.reader === "model" ? `Read by a language model (${reading.label}). Every claim is checked against the note's own words and the counts.` : `Read by fixed rules, not a model. ${reading.reason} Every claim is checked against the counts.`}</span>}</div>
      <ul className="notes">{week.notes.map((n) => <li key={n.note}><small>{n.store}, {day(n.date)}</small>{n.text} {state(n.note)}</li>)}</ul>
    </section>
  );
}
