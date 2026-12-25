import { useEffect, useState } from "react";
import { Draft, Fact, label, phrases } from "./lib";

type Props = { from: Draft; busy: boolean; model: boolean; onTry: (d: Draft) => void; onModel: (d: Draft) => void };

/** The wording of the shared read. A change to one fact is tested on every team that uses it. */
export default function Version({ from, busy, model, onTry, onModel }: Props) {
  const [facts, setFacts] = useState<Fact[]>(from.facts);
  const [at, setAt] = useState("agreed_time");
  const [says, setSays] = useState("");
  const [unless, setUnless] = useState("");
  const fact = facts.find((f) => f.name === at)!;
  useEffect(() => setFacts(from.facts), [from]);
  useEffect(() => { const f = from.facts.find((x) => x.name === at)!; setSays(f.says.join("\n")); setUnless(f.unless.join("\n")); }, [from, at]);
  const change = (more: Partial<Fact>) => setFacts(facts.map((f) => (f.name === at ? { ...f, ...more } : f)));
  const changed = JSON.stringify(facts) !== JSON.stringify(from.facts);
  return (
    <>
      <div className="tabs" role="group" aria-label="Shared facts">
        {facts.map((f) => <button key={f.name} aria-pressed={f.name === at} onClick={() => { setFacts(from.facts); setAt(f.name); }}>{label(f.name)}</button>)}
      </div>
      <div className="fields">
        <label>What a model is asked (the {fact.by} must say it)<textarea rows={4} value={fact.question} onChange={(e) => change({ question: e.target.value })} /></label>
        <label>Without a model: phrases that mean yes, one a line<textarea rows={4} value={says} onChange={(e) => { setSays(e.target.value); change({ says: phrases(e.target.value) }); }} /></label>
        <label>Not when the same line also says<textarea rows={4} value={unless} onChange={(e) => { setUnless(e.target.value); change({ unless: phrases(e.target.value) }); }} /></label>
      </div>
      <div className="actions">
        <button disabled={busy || !changed} onClick={() => onTry({ label: "Your version", facts, reads: {} })}>Test my wording on every team</button>
        {model && <button className="quiet" disabled={busy} onClick={() => onModel({ label: changed ? "Your version" : from.label, facts, reads: {} })}>Read all 24 calls with the connected model</button>}
        {!changed && <span className="dim">Change a wording or a phrase first.</span>}
      </div>
    </>
  );
}
