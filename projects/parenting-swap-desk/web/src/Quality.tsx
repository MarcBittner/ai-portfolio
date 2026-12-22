import { useEffect, useState } from "react";
import type { State } from "../../src/app.js";
import type { report } from "../../src/eval.js";
import { label } from "../../src/family.js";
import { api } from "./api.js";

type Report = ReturnType<typeof report>;
const nights = (n: { give: string | null; take: string | null }) => `${n.give ? label(n.give) : "none"} / ${n.take ? label(n.take) : "none"}`;

export function Release() {
  const [data, setData] = useState<Report>();
  useEffect(() => void api<Report>("/api/eval").then(setData), []);
  if (!data) return <p>Running the cases…</p>;
  const { bars, current, prototype } = data;
  return (
    <>
      <section>
        <h2>Can this reader ship?</h2>
        <p>Bars set before release: at least {bars.exact * 100}% of messages read exactly right, no request with the two nights reversed, no date the parent never wrote.</p>
        <div className="scroll">
          <table>
            <thead><tr><th>Reader</th><th>Exactly right</th><th>Reversed</th><th>Invented dates</th><th>Release</th></tr></thead>
            <tbody>
              {([["First prototype (word order)", prototype], ["Current reader", current]] as const).map(([name, s]) => (
                <tr key={name}>
                  <td>{name}</td><td>{s.exact} of {s.total}</td><td>{s.swapped}</td><td>{s.invented}</td>
                  <td className={s.release ? "pass" : "fail"}>{s.release ? "Passes" : "Blocked"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="muted">These are invented messages that the reader was built against. They catch regressions; they do not measure accuracy on real families. This table scores the built-in reader, not the language model, whose answers are checked one at a time.</p>
      </section>
      <section>
        <h2>Every case, current reader</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Message</th><th>Expected (needs / offers)</th><th>Read as</th><th>Result</th></tr></thead>
            <tbody>
              {current.rows.map((r) => (
                <tr key={r.message}>
                  <td className="msg">{r.message}</td><td>{nights(r.want)}</td><td>{nights(r.got)}</td>
                  <td className={r.pass ? "pass" : "fail"}>{r.pass ? "Right" : "Wrong"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}

const THEMES = [
  ["Swap agreed in messages, calendar never updated", 41, "Yes: the accepted request is the calendar change"],
  ["Parents dispute what was agreed", 33, "Yes: one record of request and answer"],
  ["Message with blame gets no reply", 27, "Yes: the note carries only the request"],
  ["Expense split questions", 22, "No: separate problem"],
] as const;

export function Scorecard({ state }: { state: State }) {
  const sent = state.requests.length;
  const answered = state.requests.filter((r) => r.status !== "waiting").length;
  const accepted = state.requests.filter((r) => r.status === "accepted").length;
  const edited = state.requests.filter((r) => r.edited).length;
  const pct = (a: number, b: number) => (b ? `${Math.round((100 * a) / b)}% (${a} of ${b})` : "no data yet");
  const rows = [
    ["Drafts that get sent", "60% or more", pct(sent, state.drafts)],
    ["Answered requests that are accepted", "50% or more", pct(accepted, answered)],
    ["Sent drafts the parent had to correct", "25% or less", pct(edited, sent)],
  ];
  return (
    <>
      <section>
        <h2>Why this problem first</h2>
        <p className="muted">Invented support tickets from 90 days, to show how the choice would be made.</p>
        <div className="scroll">
          <table>
            <thead><tr><th>Theme</th><th>Tickets</th><th>Does this build address it?</th></tr></thead>
            <tbody>{THEMES.map(([t, n, a]) => <tr key={t}><td>{t}</td><td>{n}</td><td>{a}</td></tr>)}</tbody>
          </table>
        </div>
      </section>
      <section>
        <h2>How we would judge a pilot</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Measure</th><th>Bar, set before building</th><th>This session</th></tr></thead>
            <tbody>{rows.map(([m, b, v]) => <tr key={m}><td>{m}</td><td>{b}</td><td>{v}</td></tr>)}</tbody>
          </table>
        </div>
        <p><b>Stop rule:</b> if fewer than 1 in 3 pilot parents send a second request within four weeks, stop and go back to the tickets.</p>
        <p className="muted">"This session" counts what visitors have done here since the last reset. It is not pilot data.</p>
      </section>
    </>
  );
}
