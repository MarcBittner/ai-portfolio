import { useEffect, useMemo, useRef, useState } from "react";
import { CensusPanel } from "./CensusPanel";
import { CodePanel } from "./CodePanel";
import { sampleBook } from "./core/book";
import { type Change, CHANGES, CURRENT } from "./core/changes";
import { edgePeople } from "./core/edges";
import type { Execution, Input } from "./core/execute";
import { judge, keepTest, type Report, type Verdict } from "./core/gate";
import { fingerprint, scopeText, writeRecord } from "./core/record";
import { problemsOf, suggest, type Suggestion } from "./core/repair";
import { run } from "./core/run";
import type { Book, Break, KeptTest, Scope } from "./core/types";
import { PeopleMap } from "./PeopleMap";
import { PersonPanel } from "./PersonPanel";
import { ScopeBar } from "./ScopeBar";

interface Work {
  code: string;
  scope: Scope;
  kept: KeptTest[];
  ran: { input: Input; result: Execution } | null;
  running: boolean;
  asking: boolean;
  suggestion: Suggestion | null;
  selected: string;
}

const WORDS: Record<Verdict, string> = { ship: "Ship", hold: "Hold", unproven: "Not proven", broken: "Does not run" };
const fresh = (c: Change): Work => ({ code: c.code, scope: c.scope, kept: [], ran: null, running: false, asking: false, suggestion: null, selected: "" });
const freshAll = () => Object.fromEntries(CHANGES.map((c) => [c.id, fresh(c)])) as Record<string, Work>;
const inputFor = (c: Change, book: Book, code: string, kept: KeptTest[]): Input => ({ base: CURRENT, code, book, edges: edgePeople(book.plans), own: c.tests, kept });
const reportOf = (w: Work): Report | null => (w.ran ? judge(w.ran.input, w.ran.result, w.scope) : null);

export function App() {
  const [book, setBook] = useState<Book>(sampleBook);
  const [work, setWork] = useState(freshAll);
  const [openId, setOpenId] = useState(CHANGES[0].id);
  const [census, setCensus] = useState(false);
  // An answer counts only if nothing newer was asked for the same change.
  const turn = useRef<Record<string, number>>({});

  const patch = (id: string, p: Partial<Work>) => setWork((all) => ({ ...all, [id]: { ...all[id], ...p } }));

  const replay = async (c: Change, b: Book, code: string, kept: KeptTest[], extra: Partial<Work> = {}) => {
    const mine = (turn.current[c.id] = (turn.current[c.id] ?? 0) + 1);
    patch(c.id, { running: true, asking: false, suggestion: null, ...extra });
    const input = inputFor(c, b, code, kept);
    const result = await run(input);
    if (turn.current[c.id] === mine) patch(c.id, { ran: { input, result }, running: false });
  };

  const startOver = (b: Book) => {
    const all = freshAll();
    setBook(b);
    setWork(all);
    setCensus(false);
    for (const c of CHANGES) void replay(c, b, c.code, []);
  };
  useEffect(() => startOver(book), []);

  const reports = useMemo(() => Object.fromEntries(CHANGES.map((c) => [c.id, reportOf(work[c.id])])), [work]);
  const change = CHANGES.find((c) => c.id === openId)!;
  const w = work[openId];
  const report = reports[openId];
  const isStale = (x: Work) => x.running || (x.ran !== null && x.ran.input.code !== x.code);
  const stale = isStale(w);

  const rows = report ? [...report.book, ...report.edges] : [];
  const row = rows.find((r) => r.person.id === w.selected) ?? rows.find((r) => r.person.id === report?.newBreaks[0]?.people[0]) ?? rows.find((r) => r.changed.length) ?? rows[0];

  // On one column the person is below the squares, out of sight.
  const show = (id: string) => {
    patch(change.id, { selected: id });
    if (window.matchMedia("(max-width: 900px)").matches) document.getElementById("person")?.scrollIntoView({ behavior: "smooth" });
  };

  const keep = (b: Break) => {
    const kept = [...w.kept, keepTest(b, book, w.ran!.input.edges)];
    void replay(change, book, w.code, kept, { kept, selected: row.person.id });
  };
  const isKept = (b: Break) => w.kept.some((k) => k.rule === b.rule && k.people.length === b.people.length && k.people.every((p) => b.people.includes(p.id)));

  const askRepair = async () => {
    if (!report) return;
    const mine = (turn.current[change.id] = (turn.current[change.id] ?? 0) + 1);
    patch(change.id, { asking: true, suggestion: null });
    const tryCode = async (code: string) => {
      const input = inputFor(change, book, code, w.kept);
      return judge(input, await run(input), w.scope);
    };
    const suggestion = await suggest(CURRENT, { code: w.code, intent: change.says, problems: problemsOf(report) }, tryCode);
    if (turn.current[change.id] === mine) patch(change.id, { asking: false, suggestion });
  };

  const download = async () => {
    if (!report) return;
    const text = writeRecord(change, w.code, w.scope, report, await fingerprint(w.code));
    const url = URL.createObjectURL(new Blob([text], { type: "text/markdown" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = `${report.verdict === "ship" ? "signed-off" : "sent-back"}-${change.id}.md`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };

  const edit = (code: string) => {
    turn.current[change.id] = (turn.current[change.id] ?? 0) + 1;
    patch(change.id, { code, suggestion: null, asking: false, running: false });
  };

  return (
    <>
      <header>
        <div>
          <h1>ICHRA rule change gate</h1>
          <p>Four changes to ICHRA allowance and affordability code wait for review. Which may ship? Pick one to see who it moves, out of {book.people.length.toLocaleString("en-US")} people.</p>
        </div>
        <div className="row">
          <button onClick={() => setCensus(!census)} aria-expanded={census}>Edit the census</button>
          <button onClick={() => startOver(sampleBook())}>Reset sample data</button>
        </div>
      </header>
      <main>
        {census && <CensusPanel book={book} onUse={startOver} onClose={() => setCensus(false)} />}
        <nav aria-label="Changes waiting for review">
          {CHANGES.map((c) => {
            const r = reports[c.id];
            const s = isStale(work[c.id]) || !r;
            return (
              <button key={c.id} aria-current={c.id === openId} onClick={() => setOpenId(c.id)}>
                <span>{c.title}</span>
                <b className={s ? "wait" : r.verdict}>{work[c.id].running ? "Replaying" : s ? "Edited" : WORDS[r.verdict]}</b>
              </button>
            );
          })}
        </nav>

        <section className={`verdict ${stale || !report ? "wait" : report.verdict}`} aria-live="polite">
          <p className="says"><b>Author's note:</b> {change.says}</p>
          {!report ? <h2>Replaying the census</h2> : (
            <>
              <h2><span className="word">{w.running ? "Replaying" : stale ? "Not replayed" : WORDS[report.verdict]}</span> {stale ? "The code was edited. The result below is for the version before." : report.headline}</h2>
              <dl>
                <div><dt>Author's tests</dt><dd>{report.own.filter((t) => t.pass).length} of {report.own.length} pass</dd></div>
                <div><dt>People who change</dt><dd>{report.counts.changed} of {report.counts.people}</dd></div>
                <div><dt>Break a rule</dt><dd>{report.counts.broken} people, {report.counts.edgeBroken} edge cases</dd></div>
                <div><dt>Outside the scope</dt><dd>{report.counts.outside}</dd></div>
              </dl>
              <ul>{report.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
            </>
          )}
          <div className="row">
            <button onClick={askRepair} disabled={stale || !report || report.verdict === "ship" || w.asking}>{w.asking ? "Working, can take a minute" : "Suggest a repair"}</button>
            <button className="primary" onClick={download} disabled={stale || !report}>{report?.verdict === "ship" || !report ? "Sign off and download" : "Send back and download"}</button>
          </div>
          {w.suggestion && (
            <div className="suggestion">
              <p><b>{w.suggestion.fromModel ? `Written by a model: ${w.suggestion.by}.` : `${w.suggestion.by}.`}</b> {w.suggestion.note}</p>
              {w.suggestion.repair ? (
                <>
                  {w.suggestion.repair.undone.length > 0 && <p>Undo: {w.suggestion.repair.undone.map((u) => <code key={u}>{u}</code>)}</p>}
                  <p>
                    Replayed: <b>{WORDS[w.suggestion.repair.report.verdict]}.</b> {w.suggestion.repair.report.headline}
                    {w.suggestion.repair.report.verdict === "unproven" && " No rule breaks, but the purpose of the change is lost. It needs a real fix."}
                  </p>
                  <button onClick={() => { const code = w.suggestion!.repair!.code; void replay(change, book, code, w.kept, { code }); }}>Use this code</button>
                </>
              ) : <p>No part of this change can be undone to clear every problem. It needs a person.</p>}
            </div>
          )}
        </section>

        {report && report.verdict !== "broken" && row && (
          <div className={`two ${stale ? "old" : ""}`}>
            <div>
              <PeopleMap report={report} selected={row.person.id} onSelect={show} />
              <ScopeBar scope={w.scope} declared={change.scope} onChange={(scope) => patch(change.id, { scope, suggestion: null })} />
              <p className="note">Declared by the author: {scopeText(change.scope)}.</p>
            </div>
            <PersonPanel row={row} report={report} kept={isKept} onKeep={keep} />
          </div>
        )}

        <div className="two">
          <CodePanel base={CURRENT} code={w.code} proposed={change.code} stale={stale && !w.running} running={w.running} onEdit={edit} onReplay={() => replay(change, book, w.code, w.kept)} />
          {report && (
            <section className={`panel ${stale ? "old" : ""}`} aria-labelledby="tests-title">
              <h2 id="tests-title">Tests</h2>
              <h3>Written with the change</h3>
              <ul className="tests">{report.own.map((t) => <li key={t.name} className={t.pass ? "pass" : "fail"}><b>{t.pass ? "Pass" : "Fail"}</b> {t.name}{t.detail && <small>{t.detail}</small>}</li>)}</ul>
              <h3>Kept from this review</h3>
              {report.kept.length ? (
                <ul className="tests">{report.kept.map((t, i) => <li key={i} className={t.pass ? "pass" : "fail"}><b>{t.pass ? "Pass" : "Fail"}</b> {t.name}{t.detail && <small>{t.detail}</small>}</li>)}</ul>
              ) : <p className="note">None yet. Choose a person who breaks a rule and press "Keep as a test".</p>}
            </section>
          )}
        </div>
        <footer>People, employers and premiums are invented. Percentages, poverty lines and payment amounts are the published 2025 to 2027 figures. Not legal advice.</footer>
      </main>
    </>
  );
}
