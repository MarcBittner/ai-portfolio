import type { Agent, Result } from "./api.ts";
import { count } from "./words.ts";

const WORD = { run: "May run", partly: "Runs, with firms held", stop: "Stopped" };

export function Agents({ now, late, today }: { now: Result; late: (system: string, at: string) => void; today: string }) {
  const billing = now.loads.find((l) => l.system === "billing")!;
  const before = shift(today, -56), good = shift(today, -3);
  return (
    <section className="agents" aria-label="Which agents may run">
      <h2>Which agents may run now</h2>
      {!now.agents.length && <p>The contracts name no agent.</p>}
      {now.agents.map((a) => <Card key={a.name} a={a} />)}
      {before && good && <p className="small">{billing.problem.includes("hours old")
        ? <>The billing load is late. <button className="link" onClick={() => late("billing", good)}>Let billing load again</button></>
        : <>What if a load fails over the weekend? <button className="link" onClick={() => late("billing", before)}>Make the billing load 56 hours old</button></>}</p>}
    </section>
  );
}

function shift(now: string, hours: number): string {
  const d = new Date(`${now.trim().slice(0, 16).replace(" ", "T")}:00Z`);
  if (Number.isNaN(d.getTime())) return "";
  d.setUTCHours(d.getUTCHours() + hours);
  return d.toISOString().slice(0, 16).replace("T", " ");
}

const Card = ({ a }: { a: Agent }) => (
  <article className={`agent ${a.verdict}`}>
    <h3>{a.name}</h3><p className="verdict">{WORD[a.verdict]}</p>
    <p className="does">{a.does}</p>
    {a.ready !== null && <div className="share" aria-hidden="true"><i style={{ width: `${(100 * a.ready) / Math.max(1, a.ready + a.held!)}%` }} /></div>}
    <p>{a.ready !== null && <b>{count(a.ready, "firm")} ready, {a.held} held. </b>}{a.why}</p>
    {a.held_firms.length > 0 && <details><summary>Held firms</summary><p>{a.held_firms.join(", ")}</p></details>}
  </article>
);
