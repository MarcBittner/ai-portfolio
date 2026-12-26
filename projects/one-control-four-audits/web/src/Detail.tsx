import { useState } from "react";
import type { Answer, Book, Control, RegimeId, Test } from "./types";
import { SHORT, amount, day, newest, oneAnswer, passes, square, systemOf, wants } from "./words";

export function Detail({ book, answer, control, onChange }: { book: Book; answer: Answer; control: string; onChange: (b: Book) => void }) {
  const c = book.controls.find((x) => x.id === control)!;
  const cells = answer.cells.filter((x) => x.control === c.id && x.state !== "na");
  const [system, setSystem] = useState(c.systems[c.systems.length - 1]);
  const [value, setValue] = useState("");
  const edit = (next: Partial<Control>) => onChange({ ...book, controls: book.controls.map((x) => (x.id === c.id ? { ...x, ...next } : x)) });
  const editTest = (r: RegimeId, next: Partial<Test>) => edit({ tests: { ...c.tests, [r]: { ...c.tests[r]!, ...next } } });
  const number = Number(value.replace(",", "."));
  const usable = value.trim() !== "" && Number.isFinite(number) && number >= 0 && number <= 1_000_000;
  const record = () => { onChange({ ...book, evidence: [...book.evidence, { control: c.id, system, date: book.as_of, value: number }] }); setValue(""); };
  return (
    <section className="panel" id="detail">
      <h2>{c.name}</h2>
      <p className="soft">{c.measure}{c.unit ? `, in ${c.unit}` : ""}. {c.grows_daily ? "The figure grows by one day each day, so work cannot speed it up." : `A fix takes ${c.fix_days} days.`}</p>
      <div className="scroll" tabIndex={0} role="region" aria-label="Newest readings, scrolls sideways">
        <table>
          <thead><tr><th>System</th><th>Newest reading</th>{cells.map((x) => <th key={x.regime}>{SHORT[x.regime]}<small>{wants(c, c.tests[x.regime]!.limit)}</small></th>)}</tr></thead>
          <tbody>
            {c.systems.map((id) => {
              const e = newest(book, c.id, id), s = systemOf(book, id);
              return (
                <tr key={id}><th scope="row">{s.name}<small>{s.owner}</small></th><td>{e ? <><b>{amount(c, e.value)}</b><small>{day(e.date)}</small></> : "none"}</td>
                  {cells.map((x) => <td key={x.regime}>{!s.scope.includes(x.regime) ? <span className="soft">out of scope</span> : !e ? "no reading" : passes(c, x.regime, e.value) ? <span className="yes">passes</span> : <span className="no">fails</span>}</td>)}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <h3>What it means in each audit</h3>
      <ul className="means">
        {cells.map((x) => {
          const missed = x.systems.flatMap((s) => s.windows.filter((w) => w.state === "missed").map((w) => ({ s, w })));
          const late = x.systems.flatMap((s) => s.windows.filter((w) => w.state === "open").map((w) => ({ s, w })));
          return (
            <li key={x.regime}><b>{SHORT[x.regime]}</b> ({c.tests[x.regime]!.ref}): {square(x).text}.
              {x.consequence ? ` ${x.consequence}.` : ""}
              {missed.map(({ s, w }) => <small key={s.system + w.first}>{systemOf(book, s.system).name}: {w.reading ? `${amount(c, w.reading[1])} on ${day(w.reading[0])}, and the limit is ${wants(c, c.tests[x.regime]!.limit)}` : "no reading"} in the test window {day(w.first)} to {day(w.last)}.</small>)}
              {late.slice(0, 2).map(({ s, w }) => <small key={s.system + w.first}>{systemOf(book, s.system).name}: started today, it is right on {day(w.ready!)}. The audit needs it by {day(w.last)}.</small>)}
            </li>
          );
        })}
      </ul>
      <h3>The one answer to give</h3>
      <ul>{c.systems.map((id) => <li key={id}>{oneAnswer(book, c, id)}</li>)}</ul>
      <h3>Enter a new reading, dated {day(book.as_of)}</h3>
      <form className="row" onSubmit={(e) => { e.preventDefault(); if (usable) record(); }}>
        <label>System <select value={system} onChange={(e) => setSystem(e.target.value)}>{c.systems.map((id) => <option key={id} value={id}>{systemOf(book, id).name}</option>)}</select></label>
        <label>Reading <input inputMode="decimal" className="short" value={value} onChange={(e) => setValue(e.target.value)} />{c.unit && ` ${c.unit}`}</label>
        <button disabled={!usable}>Add the reading</button>
      </form>
      <details>
        <summary>Change the limits and the time a fix takes</summary>
        <div className="fields">
          {cells.map((x) => <NumberField key={x.regime} label={`${SHORT[x.regime]}: ${c.more_is_better ? "at least" : "at most"}${c.unit ? `, ${c.unit}` : ""}`} value={c.tests[x.regime]!.limit} max={1_000_000} onSet={(limit) => editTest(x.regime, { limit })} />)}
          {!c.grows_daily && <NumberField label="Days a fix takes" value={c.fix_days} max={730} whole onSet={(fix_days) => edit({ fix_days })} />}
        </div>
      </details>
    </section>
  );
}

/** Sends a number on when it is complete, so a half-typed one is never judged. */
function NumberField({ label, value, max, whole, onSet }: { label: string; value: number; max: number; whole?: boolean; onSet: (v: number) => void }) {
  const [text, setText] = useState(String(value));
  const n = Number(text);
  const good = text.trim() !== "" && n >= 0 && n <= max && (!whole || Number.isInteger(n));
  const send = () => { if (good && n !== value) onSet(n); };
  return <label>{label}<input inputMode="decimal" value={text} aria-invalid={!good} onChange={(e) => setText(e.target.value)} onBlur={send} onKeyDown={(e) => { if (e.key === "Enter") send(); }} />{!good && <small className="no">A {whole ? "whole " : ""}number from 0 to {max.toLocaleString("en-US")}.</small>}</label>;
}
