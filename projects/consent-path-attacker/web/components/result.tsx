import type { Run } from "../lib/run";
import { notCovered, number, plural, randomText, seconds } from "../lib/text";
import type { Catalog } from "../lib/types";
import { Steps, Who } from "./steps";

const PEOPLE: Record<string, string> = {
  child: "The child", parent: "The parent", "game-a": "Game A's server", "game-b": "Game B's server", "age-partner": "The age check partner", nobody: "Nobody",
};

export function Result({ run, name, model }: { run: Run; name: (call: string) => string; model: Catalog["model"] | undefined }) {
  const d = run.done;
  if (!d) return null;
  const s = d.search;
  const c = s.coverage;
  const people = [...new Set(c.grid.map((g) => g.who))];
  const calls = [...new Set(c.grid.map((g) => g.call))];
  const cell = new Map(c.grid.map((g) => [`${g.call} ${g.who}`, g]));
  return (
    <section className="card" id="result">
      <h2>{run.findings.length ? `${plural(run.findings.length, "rule")} broken` : "Nothing found in this budget"}</h2>
      {run.request.release === "planted" && run.planted && (
        <ul className="checks">
          {run.planted.map((p) => (
            <li key={p.hole} className={p.found ? "ok" : "no"}>
              <b>{p.found ? "Found" : "Not found"}</b> {p.title}{p.found ? `, after ${seconds(p.ms)}. The attacker was not told.` : ". The budget ended first."}
            </li>
          ))}
        </ul>
      )}
      <h3>Not covered</h3>
      <ul>{notCovered(c, name).map((t) => <li key={t}>{t}</li>)}</ul>
      <h3>Covered</h3>
      <ul>
        <li>{number(s.calls)} calls in {number(s.sequences)} sequences, in {seconds(s.ms)}. {plural(c.states, "different state")} of the service.</li>
        <li>{c.pairs_tried} of {c.pairs} pairs of person and call were tried.</li>
        <li>{plural(s.races.length, "pair")} of calls sent at the same moment, up to 200 times each.</li>
        {s.calls_without_an_answer > 0 && <li>{plural(s.calls_without_an_answer, "call")} got no answer.</li>}
      </ul>
      <details>
        <summary>Every person and every call</summary>
        <div className="scroll">
          <table>
            <thead><tr><th>Call</th>{people.map((p) => <th key={p}>{PEOPLE[p] ?? p}</th>)}</tr></thead>
            <tbody>
              {calls.map((call) => (
                <tr key={call}>
                  <th scope="row">{name(call)}</th>
                  {people.map((p) => {
                    const g = cell.get(`${call} ${p}`);
                    return <td key={p}>{!g?.tried ? "not tried" : `${number(g.tried)}, ${g.accepted ? "accepted" : "always refused"}`}</td>;
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
      {s.races.length > 0 && (
        <details>
          <summary>Pairs sent at the same moment</summary>
          <div className="scroll">
            <table>
              <thead><tr><th>Calls</th><th>A rule broke</th></tr></thead>
              <tbody>{s.races.map((r, i) => <tr key={i}><td>{r.calls.split(" + ").map(name).join(" + ")}</td><td>{r.broke} of {r.tries}</td></tr>)}</tbody>
            </table>
          </div>
        </details>
      )}
      {run.random && (
        <>
          <h3>Comparison with a random order</h3>
          <p>{randomText(run.random, run.findings.length)}</p>
          {run.random.broken.length > 0 && <ul>{run.random.broken.map((b) => <li key={b.rule}>{b.text} After {number(b.after_calls)} calls, {seconds(b.after_ms)}.</li>)}</ul>}
        </>
      )}
      {run.unproved.length > 0 && (
        <>
          <h3>Seen, not proved</h3>
          <ul>{run.unproved.map((u, i) => <li key={i}>{u.text} {u.why}</li>)}</ul>
        </>
      )}
      {run.everyday && (
        <>
          <h3>Everyday paths</h3>
          {run.everyday.map((e) => (
            <details key={e.name}>
              <summary>{e.works ? "Works" : "Does not work"}: {e.name}</summary>
              {e.why && <p>{e.why}</p>}
              <Steps steps={e.steps} />
            </details>
          ))}
        </>
      )}
      <h3>Suggestions from a model</h3>
      {s.model ? (
        <>
          <p>Suggested: {s.model.suggested}. Proved by the engine: {s.model.proved}. Not readable and refused: {s.model.refused}.</p>
          {s.breaks_of_suggested_rules.map((f) => (
            <details key={f.rule.id}>
              <summary>A suggested rule was broken: {f.text}</summary>
              <p>{f.rule.rule} A person must decide if this is a real rule.</p>
              <Steps steps={f.steps} />
            </details>
          ))}
        </>
      ) : (
        <p>{model === "off" || !model ? "No model is connected." : "The model had no suggestions ready for this run."} The search works the same without one.</p>
      )}
      <p className="small">Rules file <code>{d.rules_hash.slice(0, 19)}</code>. This result does not say that the release is secure.</p>
    </section>
  );
}

export function PeopleKey() {
  return (
    <p className="small key">
      Who makes the calls: <Who name="The child" /> <Who name="The parent" /> <Who name="Game A's server" /> <Who name="Game B's server" /> <Who name="The age check partner" /> <Who name="Nobody" />
    </p>
  );
}
