import { useEffect, useRef, useState } from "react";
import { checkClause, getClause, Refused } from "./api.ts";
import type { Check, Clause, Facts } from "./types.ts";

export function ClausePanel({ f }: { f: Facts }) {
  const [clause, setClause] = useState<Clause | null>(null);
  const [text, setText] = useState("");
  const [checks, setChecks] = useState<Check[]>([]);
  const [checked, setChecked] = useState("");
  const [busy, setBusy] = useState(true);
  const [wrong, setWrong] = useState("");
  const [copied, setCopied] = useState("");
  const turn = useRef(0);
  const key = JSON.stringify(f);

  const run = async <T,>(work: () => Promise<T>, then: (x: T) => void) => {
    const mine = ++turn.current;
    setBusy(true);
    setWrong("");
    setCopied("");
    try {
      const x = await work();
      if (mine === turn.current) then(x);
    } catch (e) {
      if (mine === turn.current) setWrong(e instanceof Refused ? e.message : "That did not work. Try again.");
    } finally {
      if (mine === turn.current) setBusy(false);
    }
  };
  const write = () => run(() => getClause(f), (c) => {
    setClause(c);
    setText(c.text);
    setChecks(c.checks);
    setChecked(c.text);
  });
  // A new plan makes the old clause wrong, so it is written again.
  useEffect(() => { void write(); }, [key]); // eslint-disable-line

  const failed = checks.filter((c) => !c.ok);
  const stale = text !== checked;
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied("Copied.");
    } catch {
      setCopied("The browser did not allow it. Select the text and copy it by hand.");
    }
  };
  return (
    <section id="clause" className="panel">
      <h2>The quality clause</h2>
      {clause && <p className={`source ${clause.by}`}><b>{clause.by === "model" ? "Written by a language model" : "Written by fixed rules"}</b> {clause.why}{text !== clause.text && " You have edited it since."}</p>}
      <textarea aria-label="Clause" rows={11} maxLength={6000} value={text} disabled={!clause} onChange={(e) => { setText(e.target.value); setCopied(""); }} />
      <div className="actions">
        <button disabled={busy || !stale || !text.trim()} onClick={() => run(() => checkClause(f, text), (c) => { setChecks(c.checks); setChecked(text); })}>Check my edits</button>
        <button disabled={busy} onClick={write}>{busy ? "Working..." : "Write it again"}</button>
        <button disabled={busy || stale || failed.length > 0 || !clause} onClick={copy}>Copy the clause</button>
        <span role="status">{wrong ? <span className="bad">{wrong}</span> : copied || (stale ? "Check your edits before you copy." : failed.length ? <span className="bad">Stop: {failed[0].fault}.</span> : "")}</span>
      </div>
      <ul className={stale ? "checks stale" : "checks"}>
        {checks.map((c) => <li key={c.rule} className={c.ok ? undefined : "bad"}><b>{c.ok ? "OK" : "Stop"}</b><span>{c.says}{c.fault && `: ${c.fault}`}</span></li>)}
      </ul>
      <p className="fine">These are word checks. They do not replace a lawyer.</p>
    </section>
  );
}
