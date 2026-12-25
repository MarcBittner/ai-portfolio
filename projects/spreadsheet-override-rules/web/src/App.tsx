import { useCallback, useEffect, useRef, useState } from "react";
import { bare, post } from "./api";
import type { Answer, Field, Ideas, Rule, Study, Suggestion, Tried, Value, When, Work } from "./api";
import { explain, headline, isClear, key, open, plural, ruleSheet, show, withLimit } from "./text";

const START: Work = { file: null, name: "quotes.xlsx", sheet: null, rules: [], decided: {}, refused: [] };
const STORE = "override-rules";

function saved(): Work {
  try {
    const w = JSON.parse(sessionStorage.getItem(STORE) ?? "null");
    return w && Array.isArray(w.rules) && w.decided ? { ...START, ...w } : START;
  } catch { return START; }
}

function showCell() {
  const box = document.querySelector<HTMLElement>(".grid"), cell = box?.querySelector("td.here");
  if (!box || !cell) return;
  const b = box.getBoundingClientRect(), c = cell.getBoundingClientRect();
  if (c.right > b.right || c.left < b.left + 40) box.scrollLeft += c.left + c.width / 2 - b.left - b.width / 2;
}

const jump = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });

export function App() {
  const [work, setWork] = useState<Work>(saved);
  const [found, setStudy] = useState<Study | null>(null);
  const study = found && { ...found, suggestions: found.suggestions.filter((x) => !work.refused.includes(x.words)) };
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [cell, setCell] = useState<{ row: number; column: string } | null>(null);
  const [all, setAll] = useState(false);
  const last = useRef(0);
  const picker = useRef<HTMLInputElement>(null);

  // The page takes on a change only after the server has accepted it, so a refused file leaves the work as it was.
  const go = useCallback(async (next: Work, change?: () => Promise<{ work: Work; note?: string }>) => {
    const turn = ++last.current;
    setBusy(true); setError("");
    try {
      const made = change ? await change() : { work: next };
      const s = await post<Study>("study", made.work);
      if (turn !== last.current) return;
      setWork(made.work); setStudy(s); setNote(made.note ?? "");
      try { sessionStorage.setItem(STORE, JSON.stringify(made.work)); } catch { /* a large file may not fit; the page still works */ }
    } catch (e) {
      if (turn === last.current) setError((e as Error).message);
    } finally {
      if (turn === last.current) setBusy(false);
    }
  }, []);
  useEffect(() => { void go(saved()); }, [go]);

  const add = (rules: Rule[]) => go(work, async () => {
    let now = work, said = "";
    for (const rule of rules) {
      const r = await post<{ rules: Rule[]; note: string | null }>("add", now, { rule: bare(rule) });
      now = { ...now, rules: r.rules };
      said = r.note ?? said;
    }
    return { work: now, note: said };
  });
  const decide = (k: string, fate: string) => {
    const decided = { ...work.decided };
    if (decided[k] === fate) delete decided[k]; else decided[k] = fate;
    keep({ ...work, decided });
  };
  const refuse = (words: string) => keep({ ...work, refused: work.refused.includes(words) ? work.refused.filter((w) => w !== words) : [...work.refused, words] });
  const keep = (next: Work) => {
    setWork(next);
    try { sessionStorage.setItem(STORE, JSON.stringify(next)); } catch { /* as above */ }
  };
  const fresh = (next: Work) => { setCell(null); setAll(false); void go(next); };
  const upload = async (f: File | undefined) => {
    if (picker.current) picker.current.value = "";
    if (!f) return;
    if (f.size > 2_000_000) return setError("The workbook is larger than 2 MB. Send only the sheet and its lists.");
    const url = await new Promise<string>((ok) => {
      const r = new FileReader(); r.onload = () => ok(String(r.result)); r.onerror = () => ok(""); r.readAsDataURL(f);
    });
    fresh({ ...START, file: url.slice(url.indexOf(",") + 1), name: f.name });
  };
  const goTo = (row: number, column: string) => {
    setCell({ row, column });
    document.getElementById("sheet")?.scrollIntoView({ behavior: "smooth", block: "start" });
    requestAnimationFrame(() => {
      const box = document.querySelector<HTMLElement>(".grid"), line = document.getElementById(`r${row}`);
      if (box && line) box.scrollTop = line.offsetTop - box.clientHeight / 2;
      showCell();
    });
  };
  // On a narrow screen the formula columns lie outside the grid, so bring the chosen one into view.
  const shown = study && `${work.name} ${study.sheet}`;
  useEffect(() => { if (shown) showCell(); }, [shown]);

  return <>
    <header><div className="wide bar">
      <div><h1>Spreadsheet override rules</h1><p>For the engineer who replaces a team's spreadsheet with an app: find the rules people only ever typed over the formulas.</p></div>
      <div className="row">
        <input ref={picker} type="file" accept=".xlsx" hidden aria-label="Workbook" onChange={(e) => void upload(e.target.files?.[0])} />
        <button onClick={() => picker.current?.click()}>Use your own workbook</button>
        <button onClick={() => fresh(START)}>Reset sample data</button>
      </div>
    </div></header>
    <main className="wide" aria-busy={busy}>
      {error && <p className="error top" role="alert">{error}</p>}
      {busy && study && <p className="working" role="status">Working…</p>}
      {!study ? !error && <p>Reading the sheet…</p> : <>
        <Score s={study} work={work} busy={busy} add={add} />
        {study.sheets.length > 1 && work.file && <label className="soft">Sheet <select value={study.sheet}
          onChange={(e) => fresh({ ...work, sheet: e.target.value, rules: [], decided: {}, refused: [] })}>{study.sheets.map((n) => <option key={n}>{n}</option>)}</select></label>}
        {Object.entries(study.unread).map(([c, why]) => <p key={c} className="error">Column {c} is left out: {why}.</p>)}
        <div className="split">
          <Grid s={study} work={work} cell={cell} setCell={setCell} all={all} setAll={setAll} />
          <div><Found s={study} work={work} busy={busy} add={add} goTo={goTo} refuse={refuse} />
        <InApp s={study} note={note} busy={busy} remove={(i) => go({ ...work, rules: work.rules.filter((_, n) => n !== i) })} add={add} /></div>
        </div>
        <Leftovers s={study} work={work} decide={decide} goTo={goTo} />
        <Questions s={study} busy={busy} add={add} />
        <TryIt s={study} work={work} add={add} busy={busy} />
        <Sheet s={study} work={work} />
        <footer className="soft">{work.file ? "Your file is read in memory for each request and never stored on the server. This tab keeps it until you close the tab or press Reset sample data."
          : <>The shop, its customers and all prices are invented. <a href="/api/sample-workbook">Get the sample workbook</a>, change it in Excel and load it here.</>}</footer>
      </>}
    </main>
  </>;
}

/** The one thing to do next, on top of the page because the parts lie far apart on a phone. */
function Next({ s, left, busy, add }: { s: Study; left: number; busy: boolean; add: (r: Rule[]) => void }) {
  const clear = s.suggestions.filter(isClear), n = s.suggestions.length;
  const [text, label, act] = clear.length > 1 ? [`${clear.length} habits explain typed-over cells and no past row speaks against them.`, "Add the clear rules", () => add(clear.map((x) => x.rule))]
    : n ? [`${plural(n, "possible rule")} ${n === 1 ? "needs" : "need"} a person to look.`, "Look at the possible rules", () => jump("found")]
    : left ? [`${plural(left, "row")} ${left === 1 ? "follows" : "follow"} no rule. Ask the people who typed there.`, "Go to the leftover cells", () => jump("left")]
    : s.questions.length ? [`${plural(s.questions.length, "pair")} of rules never met in the past rows.`, "Go to the open questions", () => jump("open")]
    : ["Nothing is open.", "Go to the rule sheet", () => jump("sign")] as [string, string, () => void];
  return <div className="next"><p><b>Next:</b> {text as string}</p><button className="main" disabled={busy} onClick={act as () => void}>{label as string}</button></div>;
}

function Score({ s, work, busy, add }: { s: Study; work: Work; busy: boolean; add: (r: Rule[]) => void }) {
  const left = open(s, work.decided).length, decided = s.wrong.length - left;
  const share = (n: number) => ({ width: `${(100 * n) / s.total}%` });
  const off = Object.entries(s.off).map(([c, v]) => `In ${c}, what they typed differs from the formula by ${show(Math.round(v))} in total.`).join(" ");
  return <section className="score">
    <div>
      <h2>{headline(s)}</h2>
      <p>{s.typed > 0 && <>People typed over {plural(s.typed, "formula cell")}. {off} </>}
        {s.proof.toLocaleString("en-US")} cells nobody touched come out exactly, so the formulas are read correctly.</p>
      <Next s={s} left={left} busy={busy} add={add} />
    </div>
    <div className="tally" role="status">
      <strong><b>{s.right}</b> of {s.total}</strong> past rows come out of the new app as people kept them
      <div className="track"><i className="was" style={share(Math.min(s.before, s.right))} /><i className="won" style={share(Math.max(0, s.right - s.before))} /><i className="told" style={share(decided)} /></div>
      <span className="soft">Formulas {s.before} · rules {s.right >= s.before ? "+" : ""}{s.right - s.before} · settled by a person {decided} · open {left}</span>
    </div>
  </section>;
}

function Grid({ s, work, cell, setCell, all, setAll }: { s: Study; work: Work; cell: { row: number; column: string } | null;
  setCell: (c: { row: number; column: string }) => void; all: boolean; setAll: (v: boolean) => void }) {
  const typed = new Map(s.overrides.map((o) => [key(o.row, o.column), o.formula]));
  const differ = new Map(s.wrong.flatMap((w) => w.gaps.map((g) => [key(w.row, g.column), g] as const)));
  const marked = new Set([...s.overrides.map((o) => o.row), ...s.wrong.map((w) => w.row)]);
  const rows = s.rows.filter((r) => all || !marked.size || marked.has(r.row) || r.row === cell?.row);
  const first = s.overrides.length ? [...s.overrides].sort((a, b) => a.row - b.row)[0] : { row: s.rows[0]?.row, column: s.columns.find((c) => c.formula)?.title ?? "" };
  const at = cell ?? { row: first.row, column: first.column };
  const col = s.columns.find((c) => c.title === at.column), line = s.rows.find((r) => r.row === at.row);
  const value = line && col ? line.cells[s.columns.indexOf(col)] : null, gap = differ.get(key(at.row, at.column));
  const last = s.columns[s.columns.length - 1];
  const fate = work.decided[key(at.row, at.column)];
  let said = "";
  if (col?.formula) {
    said = line ? explain(value, typed.get(key(at.row, at.column)), gap, !!fate) : `Row ${at.row} is not among the rows shown here.`;
  }
  return <section id="sheet">
    <div className="row spread"><h3>{work.name}, sheet {s.sheet}</h3>
      <div className="row"><button aria-pressed={!all} onClick={() => setAll(false)}>Typed over</button><button aria-pressed={all} onClick={() => setAll(true)}>All rows</button></div></div>
    <div className="fx"><b>{col?.letter}{at.row}</b><code>{col?.formula ? `${col.title} ${col.formula}` : `${at.column}: ${show(value) || "empty"}`}</code></div>
    <p className="said" aria-live="polite">{said || "Press a cell of a formula column to compare it with its formula."}{said && line && last?.title.toLowerCase().includes("comment") && show(line.cells[s.columns.length - 1]) ? ` Comment: “${show(line.cells[s.columns.length - 1])}”` : ""}</p>
    <div className="grid" tabIndex={0} aria-label="Sheet"><table>
      <thead><tr className="letters"><th />{s.columns.map((c) => <th key={c.title}>{c.letter}</th>)}</tr>
        <tr><th>{s.head}</th>{s.columns.map((c) => <th key={c.title} className={c.formula ? "calc" : ""}>{c.title}</th>)}</tr></thead>
      <tbody>{rows.map((r) => <tr key={r.row} id={`r${r.row}`} className={r.row === at.row ? "on" : ""}><th>{r.row}</th>
        {r.cells.map((v, i) => {
          const c = s.columns[i], k = key(r.row, c.title), odd = differ.has(k);
          const state = odd ? (work.decided[k] ? "told" : "odd") : typed.has(k) ? "known" : "";
          const here = at.row === r.row && at.column === c.title ? " here" : "";
          return <td key={c.title} className={`${state}${here}${typeof v === "number" ? " num" : ""}`}>
            {c.formula ? <button onClick={() => setCell({ row: r.row, column: c.title })} aria-label={`${c.letter}${r.row} ${show(v) || "empty"}`}>{show(v) || " "}</button> : show(v)}</td>;
        })}</tr>)}</tbody>
    </table></div>
    <p className="soft legend"><span className="odd">differs from the new app</span><span className="known">typed over, a rule explains it</span><span className="told">settled by a person</span>
      {all && s.rows.length < s.total ? ` Shown: ${s.rows.length} of ${s.total} rows.` : !all && rows.length < marked.size ? ` Shown: ${rows.length} of ${marked.size} typed-over rows.` : ""}</p>
  </section>;
}

const Rows = ({ rows, column, goTo }: { rows: number[]; column: string; goTo: (r: number, c: string) => void }) => <>
  {rows.slice(0, 6).map((r) => <button key={r} className="link" onClick={() => goTo(r, column)}>row {r}</button>)}{rows.length > 6 && ` and ${rows.length - 6} more`}</>;

function Card({ x, busy, add, goTo, refuse }: { x: Suggestion; busy: boolean; refuse?: (words: string) => void; add: (r: Rule[]) => void; goTo: (r: number, c: string) => void }) {
  const [limit, setLimit] = useState(() => String(x.rule.when.find((w) => w[1] !== "is")?.[2] ?? ""));
  const number = Number(limit.replace(/,/g, "")), ok = !x.gap || (limit.trim() !== "" && Number.isFinite(number));
  const single = x.rule.when.filter((w) => w[1] !== "is").length === 1;
  return <li className="card">
    <h4>{x.words}</h4>
    <p>Explains {plural(x.fixes.length, "more row")}, for example <Rows rows={x.fixes.slice(0, 3)} column={x.rule.target} goTo={goTo} />.</p>
    {x.against.length > 0 && <p className="warn">Does not fit <Rows rows={x.against} column={x.rule.target} goTo={goTo} />. Look before you add it.</p>}
    {x.gap && single && <p>The limit lies between {show(x.gap.under)} and {show(x.gap.over)}. No past row says where.
      <label className="limit">Limit <input value={limit} inputMode="decimal" onChange={(e) => setLimit(e.target.value)} /></label></p>}
    <div className="row"><button className="main" disabled={busy || !ok} onClick={() => add([x.gap && single ? withLimit(x.rule, number) : x.rule])}>Make it a rule</button>
      {refuse && <button disabled={busy} onClick={() => refuse(x.words)}>Not a rule</button>}</div>
    {x.twins.map((t) => <div key={t.words} className="twin"><p>The past rows fit this just as well, so ask which one people mean: <b>{t.words}</b></p>
      <button disabled={busy} onClick={() => add([t.rule])}>Use this one instead</button></div>)}
  </li>;
}

function Found({ s, work, busy, add, goTo, refuse }: { s: Study; work: Work; busy: boolean; refuse: (words: string) => void; add: (r: Rule[]) => void; goTo: (r: number, c: string) => void }) {
  const [ideas, setIdeas] = useState<Ideas | null>(null), [asking, setAsking] = useState(false);
  const state = JSON.stringify([work.name, work.file?.length, work.sheet, work.rules]), now = useRef(state);
  now.current = state;
  useEffect(() => setIdeas(null), [state]);
  const ask = async () => {
    setAsking(true);
    const sent = state;
    try {
      const got = await post<Ideas>("ideas", work);
      if (now.current === sent) setIdeas(got);
    } catch (e) { if (now.current === sent) setIdeas({ by: null, note: (e as Error).message, kept: [], refused: [] }); }
    setAsking(false);
  };
  return <section className="found" id="found">
    <h3>Rules hiding in the typed-over cells</h3>
    {!s.suggestions.length && <p>{s.wrong.length ? "No further habit repeats often enough to be a rule. What is left is listed under the sheet." : "Every row is explained."}</p>}
    <ul>{s.suggestions.map((x) => <Card key={x.words} x={x} busy={busy} add={add} goTo={goTo} refuse={refuse} />)}</ul>
    {work.refused.map((w) => <p key={w} className="soft">You said this is not a rule: {w}. <button className="link" onClick={() => refuse(w)}>Take it back</button></p>)}
    <p className="soft">Plain code finds these, no model. Each count comes from running all {s.total} rows again.</p>
    {s.wrong.length > 0 && <button disabled={asking} onClick={() => void ask()}>{asking ? "Reading the comments…" : "Ask a model to read the comments"}</button>}
    {ideas && <div aria-live="polite"><p>{ideas.note}</p>
      <ul>{ideas.kept.map((x) => <Card key={x.words} x={x} busy={busy} add={add} goTo={goTo} />)}</ul>
      {ideas.refused.length > 0 && <><p>Refused by the replay:</p><ul className="plain">{ideas.refused.map((t, i) => <li key={i}>{t}</li>)}</ul></>}</div>}
  </section>;
}

function InApp({ s, note, busy, remove, add }: { s: Study; note: string; busy: boolean; remove: (i: number) => void; add: (r: Rule[]) => void }) {
  const calc = s.columns.filter((c) => c.formula);
  const [f, setF] = useState({ column: "", op: "is", limit: "", target: "", effect: "percent", value: "" });
  const target = calc.some((c) => c.title === f.target) ? f.target : calc[0]?.title ?? "";
  const column = s.columns.some((c) => c.title === f.column) ? f.column : s.columns.find((c) => !c.formula)?.title ?? "";
  const set = (k: string) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  const [bad, setBad] = useState("");
  const write = () => {
    const num = (t: string) => { const n = Number(t.replace(/[,%]/g, "")); return t.trim() && Number.isFinite(n) ? n : t.trim(); };
    const value = num(f.value), limit = num(f.limit);
    if (limit === "" || value === "") return setBad("Fill in both values.");
    if (f.effect !== "set" && typeof value !== "number") return setBad("The change must be a number.");
    setBad("");
    add([{ target, when: [[column, f.op, limit] as When], effect: f.effect === "percent" ? "times" : f.effect as Rule["effect"],
      value: f.effect === "percent" ? Math.round((1 + Number(value) / 100) * 1e6) / 1e6 : value }]);
  };
  return <section>
    <h3>Rules in the new app</h3>
    {s.rules.length ? <><p className="soft">For each column the first rule that fits wins.</p>
      <ol className="rules">{s.rules.map((r, i) => <li key={r.words}><span>{r.words} <em>{plural(r.used, "past row")}</em></span><button disabled={busy} onClick={() => remove(i)} aria-label={`Remove: ${r.words}`}>Remove</button></li>)}</ol></>
      : <p>None yet. The app would only run the formulas.</p>}
    {note && <p className="info" role="status">{note}</p>}
    <details><summary>Write a rule yourself</summary><div className="row form">
      <label>When<select value={column} onChange={set("column")}>{s.columns.map((c) => <option key={c.title}>{c.title}</option>)}</select></label>
      <label>Condition<select value={f.op} onChange={set("op")}><option value="is">is</option><option value="from">is at least</option><option value="below">is below</option></select></label>
      <label>Value<input value={f.limit} maxLength={200} onChange={set("limit")} /></label>
      <label>then<select value={target} onChange={set("target")}>{calc.map((c) => <option key={c.title}>{c.title}</option>)}</select></label>
      <label>Change<select value={f.effect} onChange={set("effect")}><option value="percent">changes by %</option><option value="plus">changes by amount</option><option value="set">is set to</option></select></label>
      <label>To<input value={f.value} maxLength={200} onChange={set("value")} /></label>
      <button disabled={busy} onClick={write}>Add this rule</button></div>{bad && <p className="error">{bad}</p>}</details>
  </section>;
}

function Leftovers({ s, work, decide, goTo }: { s: Study; work: Work; decide: (k: string, fate: string) => void; goTo: (r: number, c: string) => void }) {
  if (!s.wrong.length || s.suggestions.length) return null;
  const by = s.columns.findIndex((c) => /entered|typed by|owner|user/i.test(c.title)), says = s.columns.findIndex((c) => /comment|note|remark/i.test(c.title));
  const gaps = s.wrong.flatMap((w) => w.gaps.map((g) => ({ ...g, row: w.row })));
  return <section id="left">
    <h3>{plural(gaps.length, "cell")} no rule explains. Ask the person who typed {gaps.length === 1 ? "it" : "them"}</h3>
    <div className="scroll"><table className="left" aria-label="Leftover cells"><thead><tr><th>Cell</th><th className="num">Kept</th><th className="num">New app says</th><th>Typed by</th><th>Comment</th><th>What was it?</th></tr></thead>
      <tbody>{gaps.slice(0, 40).map((g) => {
        const k = key(g.row, g.column), cells = s.rows.find((r) => r.row === g.row)?.cells ?? [], fate = work.decided[k];
        return <tr key={k}><td><button className="link" onClick={() => goTo(g.row, g.column)}>{g.column}, row {g.row}</button></td><td className="num" data-name="Kept">{show(g.kept) || "empty"}</td><td className="num" data-name="New app says">{show(g.app) || "empty"}</td>
          <td data-name="Typed by">{by < 0 ? "" : show(cells[by])}</td><td className="say" data-name="Comment">{says < 0 ? "" : show(cells[says]) || "no comment"}</td>
          <td><div className="row pair"><button aria-pressed={fate === "mistake"} onClick={() => decide(k, "mistake")}>A mistake</button><button aria-pressed={fate === "once"} onClick={() => decide(k, "once")}>Right, only once</button></div></td></tr>;
      })}</tbody></table></div>
    {gaps.length > 40 && <p className="soft">Shown: 40 of {gaps.length}.</p>}
  </section>;
}

function Questions({ s, busy, add }: { s: Study; busy: boolean; add: (r: Rule[]) => void }) {
  if (!s.questions.length || s.suggestions.length) return null;
  return <section id="open">
    <h3>{plural(s.questions.length, "question")} the past rows cannot answer</h3>
    <p>These rules never met in one row. If they do in the new app, only their order decides. Ask the team, then press the answer.</p>
    <ul className="open">{s.questions.map((q) => <li key={q.words}><h4>{q.words}</h4>
      <p>{q.target} would be {q.first}, because that rule comes first.{!q.answers.length && " Write a rule for this case yourself."}</p>
      <Answers list={q.answers} busy={busy} add={add} /></li>)}</ul>
  </section>;
}

const Answers = ({ list, busy, add }: { list: Answer[]; busy: boolean; add: (r: Rule[]) => void }) =>
  <div className="row">{list.map((a) => <button key={a.label} disabled={busy} title={a.words} onClick={() => add([a.rule])}>{a.label}</button>)}</div>;

function TryIt({ s, work, add, busy }: { s: Study; work: Work; add: (r: Rule[]) => void; busy: boolean }) {
  const [fields, setFields] = useState<Field[]>([]), [mine, setMine] = useState<Record<string, string>>({});
  const [out, setOut] = useState<Tried | null>(null), [error, setError] = useState("");
  const rules = JSON.stringify([work.name, work.file?.length, work.sheet, work.rules]), now = useRef(rules);
  const again = useRef(false); // after an answer the same case is worked out again, so its effect shows where it was pressed
  now.current = rules;
  useEffect(() => {
    setOut(null); setError("");
    post<{ fields: Field[] }>("form", work).then((r) => {
      if (now.current !== rules) return;
      setFields(r.fields);
      if (again.current) { again.current = false; void run(r.fields); }
    })
      .catch((e: Error) => { if (now.current === rules) setError(e.message); });
  }, [rules]);
  useEffect(() => setMine({}), [work.name, work.file, work.sheet]);
  const value = (f: Field) => mine[f.column] ?? String(f.last);
  const run = async (fields: Field[]) => {
    setError("");
    try { const r = await post<Tried>("try", work, { inputs: Object.fromEntries(fields.map((f) => [f.column, value(f)])) }); if (now.current === rules) setOut(r); }
    catch (e) { if (now.current === rules) { setOut(null); setError((e as Error).message); } }
  };
  if (!fields.length && !error) return null;
  return <section id="try"><h3>Try the new app</h3>
    <p className="soft">The form asks only for what the formulas and your rules look at.</p>
    <form className="row form" onSubmit={(e) => { e.preventDefault(); void run(fields); }}>
      {fields.map((f) => <label key={f.column}>{f.column}{f.choices.length
        ? <select value={value(f)} onChange={(e) => { setMine({ ...mine, [f.column]: e.target.value }); setOut(null); }}>{f.choices.map((c) => <option key={c}>{c}</option>)}</select>
        : <input value={value(f)} inputMode={f.number ? "decimal" : "text"} onChange={(e) => { setMine({ ...mine, [f.column]: e.target.value }); setOut(null); }} />}</label>)}
      <button className="main">Work it out</button></form>
    {error && <p className="error" role="alert">{error}</p>}
    {out && <div className="made" role="status"><dl>{out.values.map((v) => <div key={v.column}><dt>{v.column}</dt><dd>{show(v.value as Value) || "empty"}</dd></div>)}</dl>
      {out.steps.length === 0 && <p>No rule applies. These are the plain formula results.</p>}
      {out.steps.map((x) => <div key={x.column}><p><b>{x.column}</b>: the formula gives {show(x.formula)}, the app says {show(x.value)}. {x.words}.</p>
        {x.others.length > 0 && <p className={x.seen ? "" : "warn"}>{x.others.join(". ")}: fits too, but the rule above comes first. {x.seen
          ? `${plural(x.seen, "past row")} had the same conflict.`
          : "No past row ever had both, so the sheet cannot say which one wins or whether they add up. Ask, then record the answer:"}</p>}
        {x.answers.length > 0 && <Answers list={x.answers} busy={busy} add={(r) => { again.current = true; add(r); }} />}</div>)}</div>}
  </section>;
}

function Sheet({ s, work }: { s: Study; work: Work }) {
  const text = ruleSheet(s, work.decided, work.name, work.refused), [copied, setCopied] = useState("");
  useEffect(() => setCopied(""), [text]);
  return <section id="sign"><div className="row spread"><h3>Rule sheet to sign off</h3><button onClick={() => (navigator.clipboard?.writeText(text) ?? Promise.reject()).then(() => setCopied("Copied"), () => setCopied("Select the text and copy it"))}>{copied || "Copy the rule sheet"}</button></div>
    <pre>{text}</pre></section>;
}
