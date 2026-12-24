import { useEffect, useState } from "react";
import { active, type Run } from "../lib/run";
import { fixChecks, rate, seconds } from "../lib/text";
import type { Finding, Fix } from "../lib/types";
import { Live, Queue } from "./live";
import { Looks, Steps } from "./steps";

export type Code = "go" | "curl" | null;

export async function copy(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return false;
  }
}

interface Props {
  finding: Finding;
  open: boolean;
  fixes: Fix[];
  replay: Run | undefined;
  tried: Record<string, Run>;
  held: string[]; // labels of the fixes that already held
  busy: boolean;
  code: Code;
  name: (call: string) => string;
  onOpen: () => void;
  onReplay: () => void;
  onFix: (fix: Fix) => void;
  onCode: (code: Code) => void;
}

export function FindingCard(p: Props) {
  const f = p.finding;
  return (
    <article className="card finding" id={`card-${f.rule.id}`}>
      <button type="button" className="head" aria-expanded={p.open} onClick={p.onOpen}>
        <span className="tag">Rule broken</span>
        <span className="broken">{f.text}</span>
        <span className="small">
          Found after {seconds(f.found_ms)}. {f.race ? `${f.race.broke} of ${f.race.tries} pairs.` : `${f.steps.length} calls.`} {p.open ? "Close" : "Open"}
        </span>
      </button>
      {p.open && (
        <div className="body">
          <p className="rule"><span>The rule:</span> {f.rule.rule}</p>
          {f.race && (
            <div className="rate">
              <div className="bar" aria-hidden><i style={{ width: `${(100 * f.race.broke) / f.race.tries}%` }} /></div>
              <p>{rate(f)}</p>
              <p className="small">The service writes an audit row between its read and its write. That widens the window in which the race can happen.</p>
            </div>
          )}
          <h3>The calls that break it. None can be left out.</h3>
          <Steps steps={f.steps} />
          <details>
            <summary>What the judge read afterwards</summary>
            <Looks looks={f.judge} />
          </details>
          <p className="small">
            Sent again on fresh sessions: broke {f.replays.filter((r) => r.broke).length} of {f.replays.length} times.
            {f.race && " For a race, one time means: pairs were sent until the rule broke."}
          </p>
          {f.ways.length > 0 && (
            <details>
              <summary>Other proved ways to break the same rule ({f.ways.length})</summary>
              <ul>{f.ways.map((w) => <li key={w}>{w}</li>)}</ul>
            </details>
          )}

          <div className="actions">
            <button type="button" disabled={p.busy} onClick={p.onReplay}>Run it again, step by step</button>
            <button type="button" onClick={() => p.onCode("go")}>Copy as Go test</button>
            <button type="button" onClick={() => p.onCode("curl")}>Copy as curl</button>
          </div>
          {p.code && <CodeBox key={p.code} id={`code-${f.rule.id}`} title={p.code === "go" ? "Go test" : "curl lines"} text={p.code === "go" ? f.go_test : f.curl} onClose={() => p.onCode(null)} />}
          {p.replay && <Replay id={`replay-${f.rule.id}`} run={p.replay} />}

          <h3>Apply the fix</h3>
          <p className="small">
            These fixes were written by hand. The run starts the same release with one branch replaced
            {p.held.length > 0 && <> (and with the fixes that already held: {p.held.join(", ")})</>}, and then tests it.
          </p>
          <div className="fixes">
            {p.fixes.map((x) => (
              <FixBox key={x.id} fix={x} run={p.tried[x.id]} busy={p.busy} name={p.name} onFix={() => p.onFix(x)} />
            ))}
          </div>
        </div>
      )}
    </article>
  );
}

function CodeBox({ id, title, text, onClose }: { id: string; title: string; text: string; onClose: () => void }) {
  const [note, setNote] = useState("");
  const again = async () => setNote((await copy(text)) ? "Copied." : "Your browser did not allow the copy. Select the text below.");
  // The button that opened this box says "Copy as", so the copy happens at once and the box says how it went.
  useEffect(() => { void again(); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div className="code" id={id}>
      <div className="line">
        <strong>{title}</strong>
        <button type="button" onClick={again}>Copy</button>
        <button type="button" onClick={onClose}>Close</button>
        <span className="small" role="status">{note}</span>
      </div>
      <pre>{text}</pre>
    </div>
  );
}

function Replay({ id, run }: { id: string; run: Run }) {
  // The answer of the whole replay is what the reader is waiting for; it is below the last step.
  const ended = run.verdict !== null;
  useEffect(() => {
    if (ended) document.getElementById(`${id}-verdict`)?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [ended, id]);
  return (
    <div className="replay" id={id}>
      <h3>Sent live, to a new copy of the release</h3>
      <Queue run={run} />
      {run.tries && (
        <p className="small">
          {run.tries.broke
            ? `The pair was sent until the rule broke. That took ${run.tries.tries} ${run.tries.tries === 1 ? "try" : "tries"}.`
            : "The rule did not break this time."}
        </p>
      )}
      <Steps steps={run.steps} />
      {run.state === "running" && <p className="small"><span className="pulse" aria-hidden /> Sending the next call</p>}
      {run.verdict && (
        <>
          <p id={`${id}-verdict`} className={run.verdict.broke ? "verdict bad" : "verdict good"}>
            {run.verdict.broke ? run.verdict.text : "The rule was not broken this time."}
          </p>
          <Looks looks={run.verdict.judge} />
        </>
      )}
    </div>
  );
}

function FixBox({ fix, run, busy, name, onFix }: { fix: Fix; run: Run | undefined; busy: boolean; name: (c: string) => string; onFix: () => void }) {
  const result = run?.fix;
  return (
    <div className="fix" id={`fix-${fix.id}`}>
      <button type="button" disabled={busy} onClick={onFix}>{fix.label}</button>
      <details>
        <summary>Show the change</summary>
        <pre className="diff">{fix.diff.map((l, i) => <span key={i} className={l.op === "+" ? "add" : l.op === "-" ? "del" : ""}>{`${l.op} ${l.text}\n`}</span>)}</pre>
      </details>
      {run && <Live run={run} name={name} />}
      {run && active(run) && run.proof && (
        <p className="small">The same proof, sent again: the rule broke {run.proof.broke} of {run.proof.tries} times.</p>
      )}
      {result && (
        <>
          <p className={result.holds ? "verdict good" : "verdict bad"}>
            {result.holds ? "This fix held in this budget." : "This fix does not hold."}
          </p>
          <ul className="checks">
            {fixChecks(result, run.proof, run.everyday).map((c) => (
              <li key={c.text} className={c.ok ? "ok" : "no"}><b>{c.ok ? "Yes" : "No"}</b> {c.text}</li>
            ))}
          </ul>
          {result.still_open.length > 0 && (
            <p className="small">This release also breaks {result.still_open.length === 1 ? "another rule" : `${result.still_open.length} other rules`}. This fix is not about {result.still_open.length === 1 ? "it" : "them"}.</p>
          )}
        </>
      )}
      {run?.proof && (
        <details>
          <summary>The calls of the proof on the fixed release</summary>
          <Steps steps={run.proof.steps} />
        </details>
      )}
    </div>
  );
}
