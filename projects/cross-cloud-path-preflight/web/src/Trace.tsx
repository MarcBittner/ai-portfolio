import type { Answer, Leg, PathRow } from "./types";
import { sameHop, short } from "./view";

const LEGS = [
  ["name", "Name lookup"],
  ["request", "Request"],
  ["reply", "Reply"],
] as const;

function Hops({ leg, other, changed }: { leg: Leg; other: Leg | null; changed: Set<string> }) {
  return (
    <ol className="hops">
      {leg.hops.map((h, i) => {
        const bad = h.ok === false ? "bad" : h.ok === null ? "unsure" : "";
        const mine = h.by.filter((b) => changed.has(b));
        return (
          <li key={i} className={`${bad} ${!bad && other && sameHop(h, other.hops) ? "same" : ""}`}>
            <span className={`cloud ${h.cloud}`}>{h.cloud === "aws" ? "AWS" : h.cloud === "azure" ? "Azure" : "Plan"}</span>
            <span>
              {h.text}
              {mine.map((b) => (
                <span key={b} className="chip">
                  changed by this plan: {short(b)}
                </span>
              ))}
            </span>
          </li>
        );
      })}
    </ol>
  );
}

function Side({ title, answer, other, changed }: { title: string; answer: Answer; other: Answer; changed: Set<string> }) {
  const t = answer.trace;
  return (
    <div className="side">
      <h4>{title}</h4>
      {!t && <p>{answer.text}</p>}
      {t && (
        <p className="from">
          From {t.source} in {t.subnet}
          {t.target ? ` to ${t.target}` : ""}
        </p>
      )}
      {t &&
        LEGS.map(([key, label]) => {
          const leg = t[key];
          if (!leg) return null;
          return (
            <div key={key}>
              <h5>
                {label}: <span className={leg.arrived ? "yes" : "no"}>{leg.arrived ? (key === "name" ? "answered" : "arrives") : key === "name" ? "no answer" : "does not arrive"}</span>
              </h5>
              <Hops leg={leg} other={other.trace?.[key] ?? null} changed={changed} />
            </div>
          );
        })}
    </div>
  );
}

export function Trace({ path, changed }: { path: PathRow; changed: Set<string> }) {
  return (
    <div className="trace">
      {(path.impact || path.owner) && (
        <p>
          {path.impact} {path.owner && <span className="muted">Owner: {path.owner}</span>}
        </p>
      )}
      {path.causes.length > 0 && (
        <p>
          <b>What causes it:</b> {path.causes.map(short).join(", ")}. {path.causes.length > 1 ? "Holding back only one of them does not help." : "Without it the path is as today."}
        </p>
      )}
      <div className="sides">
        <Side title="Today" answer={path.today} other={path.after} changed={new Set()} />
        <Side title="After this plan" answer={path.after} other={path.today} changed={changed} />
      </div>
      <p className="muted">
        {path.after.tried === 1 ? "One pair of addresses was tried." : `${path.after.tried} pairs of addresses were tried, one for each group the rules treat alike. This is the one that decides.`}
      </p>
    </div>
  );
}
