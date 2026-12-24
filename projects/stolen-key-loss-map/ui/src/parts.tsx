import type { ReactNode } from "react";
import type { Live, Outcome, Report, Told } from "./types";
import { answerTo, byLoss, clock, comparison, depth, full, outcomeOf, short } from "./view";

export function Panel(p: { id: string; title: string; children: ReactNode; side?: ReactNode }) {
  return (
    <section id={p.id} className="panel">
      <div className="head"><h2>{p.title}</h2>{p.side}</div>
      {p.children}
    </section>
  );
}

export function Diff({ text }: { text: string }) {
  return (
    <pre className="diff">
      {text.trimEnd().split("\n").map((line, i) => {
        const kind = /^(---|\+\+\+|@@)/.test(line) ? "meta" : line[0] === "+" ? "plus" : line[0] === "-" ? "minus" : "";
        return <span key={i} className={kind}>{line + "\n"}</span>;
      })}
    </pre>
  );
}

const same = (a: string[], b: string[]) => a.length === b.length && a.every((x) => b.includes(x));

export function KeyTable(p: { report: Report; stolen: string[]; pick: (ids: string[]) => void }) {
  return (
    <div className="scroll">
      <table className="keys">
        <thead><tr><th>Key</th><th>Who holds it</th><th>What it may do</th><th className="num">Largest loss alone</th><th>How it ends</th></tr></thead>
        <tbody>
          {byLoss(p.report.rows).map((r) => (
            <tr key={r.id} className={same(p.stolen, [r.id]) ? "picked" : ""}>
              <th scope="row">
                <button className="link" onClick={() => p.pick([r.id])}>{r.title}</button>
                {r.kind === "key" && r.names.length > 1 && <small className="warn">also signs as {r.names.slice(1).join(", ").replaceAll("_", " ")}</small>}
              </th>
              <td data-label="Held by">
                {r.holder}
                {r.signers.map((s) => (
                  <small key={s.name} title={s.how.join("; ")}>
                    can sign: <b>{s.name}</b>{s.from_outside.length > 0 && <> from {s.from_outside.join(", ")}</>}
                  </small>
                ))}
              </td>
              <td data-label="May">{r.may.join("; ")}</td>
              <td className={`num d${depth(r.loss)}`}><b>{full(r.loss)}</b></td>
              <td data-label="Ends">{r.ends}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Matrix(p: { report: Report; stolen: string[]; pick: (ids: string[]) => void }) {
  const ids = p.report.rows.map((r) => r.id);
  const name = (id: string) => id.replace("login:", "").replaceAll("_", " ");
  return (
    <div className="scroll">
      <table className="matrix">
        <thead><tr><td />{ids.map((id) => <th key={id} scope="col">{name(id)}</th>)}</tr></thead>
        <tbody>
          {ids.map((a, i) => (
            <tr key={a}>
              <th scope="row">{name(a)}</th>
              {ids.map((b, j) => {
                if (j < i) return <td key={b} className="none" />;
                const set = i === j ? [a] : [a, b];
                const o = outcomeOf(p.report, set);
                if (!o) return <td key={b} />;
                const label = `${set.map(name).join(" and ")}: ${full(o.loss)}${o.breaks_rule ? ", makes tokens without a bond" : ""}`;
                return (
                  <td key={b} className={`d${depth(o.loss)} ${same(p.stolen, set) ? "picked" : ""}`}>
                    <button title={label} aria-label={label} onClick={() => p.pick(set)}>{short(o.loss)}{o.breaks_rule && <sup>!</sup>}</button>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Steps({ outcome, told }: { outcome: Outcome; told?: Told[] }) {
  const stopped = told?.find((t) => !t.ok);
  return (
    <ol className="steps">
      {outcome.steps.map((s, i) => {
        const answer = told && answerTo(told, s.n);
        const skipped = stopped && (s.n == null || s.n > stopped.n);
        return (
          <li key={i} className={`${s.by_thief ? "" : "company"} ${skipped ? "skipped" : ""}`}>
            <span className="n">{s.n ?? "•"}</span>
            <span className="at">{s.at}</span>
            <div>
              <p>{s.text}</p>
              <small>{s.by_thief ? "Allowed by: " : ""}{s.rule}</small>
              {answer && <small className={answer.ok ? "yes" : "no"}>{answer.ok ? "Done" : "Not done"} at {clock(answer.at_minute)}: {answer.answer}</small>}
            </div>
            <span className="so-far"><small>lost so far</small>{full(s.loss_so_far)}</span>
          </li>
        );
      })}
    </ol>
  );
}

export function Numbers({ live }: { live: Live }) {
  const c = comparison(live.run.computed, live.measured, live.run.finished);
  return (
    <div className="tiles">
      {live.run.outcome && (
        <>
          <div><small>Computed loss (search)</small><strong>{full(live.run.computed)}</strong></div>
          <div><small>Measured loss (ledger accounts)</small><strong>{full(live.measured)}</strong></div>
          <div className={c.state}><small>Compared</small><strong className="word">{c.text}</strong></div>
        </>
      )}
      <div><small>Tokens without a bond, now</small><strong>{full(live.without_a_bond)}</strong></div>
      <div><small>Clock of the system</small><strong>{clock(live.minute)}</strong></div>
      {live.pause_after && (
        <div><small>First bad token to first pause</small><strong>{live.pause_after.minutes} min</strong><small>{live.pause_after.ms} ms of real time</small></div>
      )}
    </div>
  );
}
