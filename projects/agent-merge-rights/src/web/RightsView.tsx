import { Fragment, useState } from "react";
import { NEVER, type Policy } from "../core/policy.ts";
import ruleSource from "../core/rights.ts?raw";
import { judge, type PartReport } from "../core/rights.ts";
import { sentence } from "../core/sentences.ts";
import type { MeasuredChange } from "../engine/measure.ts";

const ruleCode = ruleSource.slice(ruleSource.indexOf("/** Lower end"), ruleSource.indexOf("export function furtherCatches")).trim();
const SAID = { allowed: "agents may merge", "below the limit": "below the limit", "too little": "too little to judge" };
const percent = (share: number) => `${Math.round(share * 100)} %`;

interface Props {
  parts: PartReport[];
  requests: number;
  policy: Policy;
  setPolicy: (policy: Policy) => void;
  show?: (change: MeasuredChange) => void;
}

export function RightsView({ parts, requests, policy, setPolicy, show }: Props) {
  const [open, setOpen] = useState<string | null>(null);
  return (
    <>
      <div className="box">
        <table className="parts">
          <thead>
            <tr><th>Part</th><th>Wrong changes caught</th><th>Merge requests</th><th>Right</th><th>Worst change that got through</th></tr>
          </thead>
          <tbody>
            {parts.map((part) => (
              <Fragment key={part.name}>
                <tr>
                  <th scope="row">{part.name}</th>
                  <td><Bar part={part} limit={policy.rule.limit} /></td>
                  <td className="number share">{requests === 0 ? "-" : percent(part.touching / requests)}</td>
                  <td className="earned"><Right part={part} /></td>
                  <td>
                    {part.worst ? <p className="worst">{part.worst.sentence}</p> : <p className="worst">None. The tests noticed every change.</p>}
                    {part.through.length + part.same.length > 0 && <button className="link" aria-expanded={open === part.name} onClick={() => setOpen(open === part.name ? null : part.name)}>
                      {open === part.name ? "Close" : `All ${part.through.length} that got through${part.same.length ? `, ${part.same.length} marked` : ""}`}
                    </button>}
                  </td>
                </tr>
                {open === part.name && <tr className="open"><td colSpan={5}><Through part={part} policy={policy} setPolicy={setPolicy} show={show} /></td></tr>}
              </Fragment>
            ))}
          </tbody>
        </table>
      </div>
      <p className="note">Dark bar: the share of wrong changes that the tests notice at least (lower end of the 95 % interval). Light bar: the share caught in this run. The line is the limit. The dark bar has to pass it.</p>
      <Rule policy={policy} setPolicy={setPolicy} />
    </>
  );
}

function Bar({ part, limit }: { part: PartReport; limit: number }) {
  const share = part.tried === 0 ? 0 : part.caught / part.tried;
  return (
    <div className="measure">
      <div className={`bar ${part.right}`} aria-hidden="true">
        <i style={{ width: `${share * 100}%` }} /><b style={{ width: `${part.low * 100}%` }} /><u style={{ left: `${limit * 100}%` }} />
      </div>
      <span>{part.caught} of {part.tried}{part.timedOut > 0 && <small> ({part.timedOut} by time-out)</small>}</span>
      {part.lines.total > 0 && <small>{percent(part.lines.covered / part.lines.total)} of lines run by tests</small>}
      {part.same.length > 0 && <small>{part.same.length} not counted: marked as same behaviour by a person</small>}
      {part.ignored > 0 && <small>{part.ignored} left out by the Stryker configuration</small>}
    </div>
  );
}

function Right({ part }: { part: PartReport }) {
  return <><span className={`right ${part.right}`}>{part.right === "agents" ? "agents may merge" : "a person must approve"}</span><small className="why">{part.why}</small></>;
}

function Through({ part, policy, setPolicy, show }: { part: PartReport; policy: Policy; setPolicy: Props["setPolicy"]; show: Props["show"] }) {
  const [marking, setMarking] = useState<string | null>(null);
  const [reason, setReason] = useState("");
  const mark = (change: MeasuredChange) => {
    setPolicy({ ...policy, sameBehaviour: [...policy.sameBehaviour, { change: change.key, reason: reason.trim() }] });
    setMarking(null);
    setReason("");
  };
  return (
    <div className="through">
      <ul>
        {part.through.map((change) => (
          <li key={change.key}>
            <span>{sentence(change)} <code>{change.file.split("/").at(-1)}:{change.line}</code></span>
            {show && <button onClick={() => show(change)}>Show</button>}
            {marking !== change.key && <button onClick={() => { setMarking(change.key); setReason(""); }}>Mark as same behaviour</button>}
            {marking === change.key && (
              <form onSubmit={(event) => { event.preventDefault(); if (reason.trim()) mark(change); }}>
                <label>Why does no input show a difference? <input autoFocus value={reason} onChange={(event) => setReason(event.target.value)} maxLength={300} required /></label>
                <button type="submit" disabled={!reason.trim()}>Mark it</button>
                <button type="button" onClick={() => setMarking(null)}>Cancel</button>
              </form>
            )}
          </li>
        ))}
        {part.same.map(({ change, reason: why }) => (
          <li key={change.key} className="same">
            <span>{sentence(change)} <em>Same behaviour: {why}</em></span>
            <button onClick={() => setPolicy({ ...policy, sameBehaviour: policy.sameBehaviour.filter((one) => one.change !== change.key) })}>Count it again</button>
          </li>
        ))}
      </ul>
      <p className="note">Some changes do not alter what the code does, and no test can catch them. Only a person marks one, with a reason. The mark is written into the rights file and stays visible here.</p>
    </div>
  );
}

function Rule({ policy, setPolicy }: Pick<Props, "policy" | "setPolicy">) {
  const { rule } = policy;
  const [limit, setLimit] = useState(String(Math.round(rule.limit * 100)));
  const value = Number(limit);
  const valid = limit.trim() !== "" && value >= 1 && value <= 99;
  const change = (text: string) => {
    setLimit(text);
    const next = Number(text);
    if (text.trim() !== "" && next >= 1 && next <= 99) setPolicy({ ...policy, rule: { ...rule, limit: next / 100 } });
  };
  return (
    <section className="rule">
      <h2>When a part earns the right</h2>
      <p>
        At least {rule.minTried} wrong changes were tried, and the lower end of the 95 % interval of the share caught is above{" "}
        <label className="inline"><input type="number" min={1} max={99} value={limit} aria-label="Limit in percent" onChange={(event) => change(event.target.value)} /> %</label>.
        {!valid && <strong role="alert"> The limit is a number from 1 to 99.</strong>}
      </p>
      <ul className="plain">
        {[[6, 6], [45, 50], [46, 50]].map(([caught, tried]) => <li key={`${caught}/${tried}`}>{caught} of {tried} caught: <strong>{SAID[judge(caught!, tried!, rule)]}</strong></li>)}
      </ul>
      <p>CI, infrastructure, secrets, payments and the rights file never qualify. That is a list, not a score.</p>
      <details><summary>The rule as code</summary><pre>{ruleCode}</pre></details>
      <details><summary>The list of paths</summary><pre>{Object.entries(NEVER).map(([name, paths]) => `${name}: ${paths.join("  ")}`).join("\n")}</pre></details>
    </section>
  );
}
