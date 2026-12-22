import { useState } from "react";
import { post } from "./api";
import Ask from "./Ask";
import { type Case, dec, label, num, pct, type Score, type TypeData, VERDICT } from "./model";
import { Badge, Cases, Stat, useData, Wait } from "./parts";

type Tried = Score & { errors: number; later_cases: number; error_cases: Case[]; rule_text: string[][] };

function RuleText({ t }: { t: TypeData }) {
  if (t.approve_every_case)
    return (
      <p className="rule">
        Approve without review: no AI needed. Experts approved {num(t.right)} of {num(t.covered)} later cases, so there is no condition to check and nothing a model adds.
      </p>
    );
  if (!t.rule_text.length) return <p className="rule">No rule. No group of earlier cases was approved at least 90 % of the time.</p>;
  return (
    <div className="rule">
      <p>
        {t.verdict === "run_alone" ? "Approve alone when any one of these holds." : "Not earned, so every case still goes to a person. The rule would approve a case when any one of these holds."} A live case with a
        question left unanswered always goes to a person.
      </p>
      <ol>
        {t.rule_text.map((path, i) => (
          <li key={i}>
            <ul>
              {path.map((c) => (
                <li key={c}>{c}</li>
              ))}
            </ul>
            <span className="muted">
              Earlier cases: {t.rule.paths[i].train_approved} of {t.rule.paths[i].train_n} approved.
            </span>
          </li>
        ))}
      </ol>
    </div>
  );
}

function TryRule({ slug, t }: { slug: string; t: TypeData }) {
  const [picked, setPicked] = useState<Record<string, string>>({});
  const [out, setOut] = useState<{ label: string; r: Tried } | null>(null);
  const [error, setError] = useState("");
  const run = (label: string, paths: { condition: string; holds: boolean }[][]) => {
    setError("");
    post<Tried>(`/api/rule/${slug}`, { type: t.type, paths })
      .then((r) => setOut({ label, r }))
      .catch((e: Error) => setError(e.message));
  };
  const chosen = Object.entries(picked).filter(([, v]) => v);
  return (
    <section className="panel" data-tour="shortcut">
      <h2>The tempting shortcut</h2>
      <p>
        Approving everything here is right {pct(t.approve_every.precision)} of the time over all {num(t.approve_every.n)} later cases. It sounds good enough. Put it to the gate.
      </p>
      <button className="primary" onClick={() => run("Approve every case", [[]])}>
        Test “approve every case”
      </button>
      {t.criteria.length > 0 && (
        <details>
          <summary>Or build your own rule from the questions</summary>
          <div className="builder">
            {t.criteria.map((c) => (
              <label key={c.key}>
                <span>{c.question}</span>
                <select value={picked[c.key] ?? ""} onChange={(e) => setPicked({ ...picked, [c.key]: e.target.value })}>
                  <option value="">any</option>
                  <option value="yes">must be yes</option>
                  <option value="no">must be no</option>
                </select>
              </label>
            ))}
          </div>
          <button disabled={!chosen.length} onClick={() => run("Your rule", [chosen.map(([k, v]) => ({ condition: `${k}=${v}`, holds: true }))])}>
            Test my rule on later cases
          </button>
        </details>
      )}
      {error && <p className="error">{error}</p>}
      {out && (
        <div className={`gate ${out.r.verdict === "run_alone" ? "pass" : out.r.verdict === "no_ai" ? "neutral" : "block"}`} role="status">
          <h3>
            {out.label}: {out.r.verdict === "run_alone" ? "passes the gate" : out.r.verdict === "no_ai" ? "passes, and needs no AI" : "blocked by the gate"}
          </h3>
          <p>
            It would have approved {num(out.r.covered)} later cases and been wrong on {num(out.r.errors)}. Right {pct(out.r.precision, 1)} of the time, floor {dec(out.r.floor)}. {out.r.why}
          </p>
          {out.r.errors > 0 && (
            <details>
              <summary>Cases it would have approved that the expert denied</summary>
              <Cases cases={out.r.error_cases} empty="" />
            </details>
          )}
          {t.criteria.length > 0 && <p className="muted">You have now seen the later cases. A rule shaped by this needs fresh cases before it counts.</p>}
        </div>
      )}
    </section>
  );
}

export default function TypeView({ slug, name, back }: { slug: string; name: string; back: () => void }) {
  const { data: t, error } = useData<TypeData>(`/api/type/${slug}?type=${encodeURIComponent(name)}`);
  if (!t) return <Wait error={error} />;
  const b = t.facts_bias;
  const rate = (s: { n: number; approved: number }) => (s.n ? pct(s.approved / s.n) : "n/a");
  return (
    <>
      <p>
        <button className="link" onClick={back}>
          ← The map
        </button>
      </p>
      <section className="hero" data-tour="verdict">
        <h1>{label(t)}</h1>
        {t.label && t.label !== t.type && <p className="sub">Category in the data: {t.type}</p>}
        <p>
          <Badge v={t.verdict} />
        </p>
        <p className="lead">{t.why}</p>
        <div className="stats">
          <Stat label={t.approve_every_case ? "Later cases approved without review" : "Later cases the rule would approve"} value={num(t.covered)} note={`of ${num(t.later_cases)} (${pct(t.coverage)})`} />
          <Stat label="Of those, the expert denied" value={num(t.errors)} note={t.covered ? `${pct(t.precision, 1)} right` : "nothing approved"} />
          <Stat label="Floor" value={t.covered ? dec(t.floor) : "n/a"} note={t.covered ? (t.passes_strict ? "also passes 0.95" : "does not pass 0.95") : undefined} />
          <Stat label="Floor, allowing for many kinds tested" value={t.covered && t.floor_many !== undefined ? dec(t.floor_many) : "n/a"} note="Bonferroni correction" />
        </div>
      </section>

      <section className="panel" data-tour="rule">
        <h2>The rule</h2>
        <RuleText t={t} />
        {t.verdict === "suggest" && t.more_cases !== null && t.more_cases > 0 && t.more_cases <= 1000 && (
          <p>
            <strong>Cost of proof:</strong> at this error rate, about {num(t.more_cases)} more reviewed cases would settle it.
          </p>
        )}
        <p className="muted">
          {t.approve_every_case ? "" : t.kind === "model" ? "Questions written by a model from earlier reviews only, then tested on later ones." : "Built from words in the earlier facts and from case attributes. No model."}
          {t.keyword_comparison && !t.approve_every_case && ` A rule from keywords alone, for comparison: approves ${num(t.keyword_comparison.covered)}, floor ${t.keyword_comparison.covered ? dec(t.keyword_comparison.floor) : "n/a"}, ${VERDICT[t.keyword_comparison.verdict].word.toLowerCase()}.`}
        </p>
        <h3>Every case it got wrong</h3>
        <Cases cases={t.error_cases} empty={t.covered ? "None in the later cases." : "It approves nothing, so there is nothing to get wrong."} />
        {t.errors > t.error_cases.length && <p className="muted">Showing {t.error_cases.length} of {t.errors}.</p>}
      </section>

      <TryRule key={t.type} slug={slug} t={t} />

      <section className="panel">
        <h2>Read this before trusting the number</h2>
        {b.later_without.n > 0 && (
          <p>
            Later reviews that record facts: {num(b.later_with.n)}, approved {rate(b.later_with)}. Later reviews with no usable facts: {num(b.later_without.n)}, approved {rate(b.later_without)}. A reviewer writes more when the outcome goes one way. An intake record written before review does not do that, so test on yours.
          </p>
        )}
        {t.years.length > 1 && (
          <div className="scroll">
            <table className="narrow">
              <caption>Share approved by review year</caption>
              <thead>
                <tr>
                  {t.years.map((y) => (
                    <th key={y.year} className="r">
                      {y.year}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                <tr>
                  {t.years.map((y) => (
                    <td key={y.year} className="r">
                      {pct(y.approved / y.n)}
                      <div className="muted">{num(y.n)}</div>
                    </td>
                  ))}
                </tr>
              </tbody>
            </table>
          </div>
        )}
      </section>

      {t.pairs.length > 0 && <Ask slug={slug} t={t} />}

      {t.criteria.some((c) => c.quote) && (
        <section className="panel">
          <h2>Where each question came from</h2>
          <p className="muted">Each quote was checked by code to appear word for word in that review. A question whose quote is not found is dropped.</p>
          <ul className="quotes">
            {t.criteria.map((c) => (
              <li key={c.key}>
                {c.question}
                <q>{c.quote}</q>
                <code>{c.case_id}</code>
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}
