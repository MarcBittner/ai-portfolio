import { useState, type ReactNode } from "react";
import { nf } from "./logic";
import type { Decisions, Plan, Question } from "./types";

const ROUTE = { nothing: "", in_place: "in place", rebuild: "rebuild" };

function Ask({ q, chosen, onChoose }: { q: Question; chosen: string | undefined; onChoose: (id: string, value: string) => void }) {
  return (
    <fieldset className={chosen ? "ask answered" : "ask"}>
      <legend>{q.title}</legend>
      <p>{q.detail}</p>
      {q.samples.length > 0 && (
        <p className="samples">
          {q.samples.map((s) => (
            <span key={s.value}>
              <code>{s.value === "" ? "(empty text)" : s.value}</code> × {nf.format(s.count)}
            </span>
          ))}
        </p>
      )}
      {q.options.map((o) => (
        <label key={o.value}>
          <input type="radio" name={q.id} checked={chosen === o.value} onChange={() => onChoose(q.id, o.value)} />
          <span>
            <b>{o.label}</b> {o.effect}
          </span>
        </label>
      ))}
    </fieldset>
  );
}

function CopySql({ plan }: { plan: Plan }) {
  const [copied, setCopied] = useState("Copy all SQL");
  const text = "-- '...' stands for the id of each partition in turn\n\n" + plan.steps.map((s) => `-- ${s.title}\n${s.sql.map((q) => `${q};`).join("\n\n")}`).join("\n\n");
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied("Copied");
    } catch {
      setCopied("The browser did not allow it");
    }
  };
  return (
    <button className="quiet" onClick={copy}>
      {copied}
    </button>
  );
}

interface Props {
  plan: Plan;
  decisions: Decisions;
  onChoose: (id: string, value: string) => void;
  /** The button that starts it, below the questions it waits for. */
  children: ReactNode;
}

export function PlanView({ plan, decisions, onChoose, children }: Props) {
  return (
    <>
      {plan.blockers.map((b) => (
        <div className="block" key={b.title}>
          <h3>{b.title}</h3>
          <p>{b.fix}</p>
        </div>
      ))}
      {plan.questions.map((q) => (
        <Ask key={q.id} q={q} chosen={decisions[q.id]} onChoose={onChoose} />
      ))}
      {children}
      {plan.naive.length > 0 && (
        <section className="naive">
          <h3>What the plain diff would do</h3>
          {plan.naive.map((n) => (
            <div key={n.sql}>
              <pre>{n.sql}</pre>
              <p>{n.effect}</p>
            </div>
          ))}
        </section>
      )}
      {plan.changes.length > 0 && (
        <section>
          <h3>What changes, and why it goes this way</h3>
          <ul className="changes">
            {plan.changes.map((c) => (
              <li key={c.title}>
                <span className={`tag ${c.route}`}>{ROUTE[c.route]}</span>
                <span>
                  <b>{c.title}.</b> {c.why}
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}
      {plan.steps.length > 0 && (
        <section>
          <div className="row">
            <h3>The rollout, step by step</h3>
            <CopySql plan={plan} />
          </div>
          <ol className="steps">
            {plan.steps.map((s) => (
              <li key={s.key}>
                <details>
                  <summary>
                    {s.title}
                    {s.holds_writes && <span className="tag held">writes wait</span>}
                  </summary>
                  <p>{s.detail}</p>
                  <pre>{s.sql.map((q) => `${q};`).join("\n\n")}</pre>
                </details>
              </li>
            ))}
          </ol>
        </section>
      )}
    </>
  );
}
