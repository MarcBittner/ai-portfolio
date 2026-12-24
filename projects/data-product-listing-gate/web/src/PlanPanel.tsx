import { useEffect, useState } from "react";
import { getPlan, getRecord, Refused, runSteps, type Files, type Inputs, type Plan, type Product } from "./api";
import { LATE_TEAM, short, stopWarning } from "./view";

type Props = {
  inputs: Inputs;
  product: Product;
  onLateGrant: () => Promise<boolean>;
  onRan: (files: Files) => Promise<boolean>;
  onDone: () => void;
};

const steps = (n: number) => `${n} ${n === 1 ? "step" : "steps"}`;
const reads = (n: number) => `${n} open ${n === 1 ? "read" : "reads"}`;

export default function PlanPanel({ inputs, product, onLateGrant, onRan, onDone }: Props) {
  const [plan, setPlan] = useState<Plan | null>(null);
  const [upTo, setUpTo] = useState(1);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ text: string; bad: boolean; at?: Inputs } | null>(null);
  // The plan belongs to the files it was made for. The server decides; this only words the hint.
  const [madeFor, setMadeFor] = useState<Inputs | null>(null);

  // A message speaks about the files and date it was written for. When those change, it goes.
  useEffect(() => {
    if (message && !message.at) setMessage({ ...message, at: inputs });
    else if (message && message.at !== inputs) setMessage(null);
  }, [message, inputs]);

  async function work(job: () => Promise<void>) {
    setBusy(true);
    try {
      await job();
    } catch (e) {
      setMessage({ text: (e as Refused).message, bad: true });
    } finally {
      setBusy(false);
    }
  }

  const make = () =>
    work(async () => {
      const p = await getPlan(inputs, product.name);
      setPlan(p);
      setMadeFor(inputs);
      setUpTo(Math.max(1, p.steps.length));
      setMessage(null);
    });

  const run = () =>
    work(async () => {
      if (!plan) return;
      const { files } = await runSteps(inputs, plan, upTo);
      const total = plan.steps.length;
      const after = plan.steps[upTo - 1].open;
      if (!(await onRan(files))) return;
      setPlan(null);
      setMessage({
        text: upTo < total
          ? `The run stopped after step ${upTo} of ${total}. ${reads(after)} left. Make the plan again: it starts from here.`
          : `All ${steps(total)} ran. ${reads(after)} left in this product.`,
        bad: false,
      });
      onDone();
    });

  const late = () =>
    work(async () => {
      if (await onLateGrant())
        setMessage({ text: `Someone just gave ${LATE_TEAM} the whole schema. The plan above was made before that. Try to run it.`, bad: false });
    });

  const save = () =>
    work(async () => {
      const url = URL.createObjectURL(new Blob([await getRecord(inputs, product.name)], { type: "text/markdown" }));
      const a = Object.assign(document.createElement("a"), {
        href: url, download: `listing-decision-${product.name.toLowerCase().replace(/[^a-z0-9]+/g, "-")}.md`,
      });
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    });

  const old = plan !== null && madeFor !== inputs;
  const running = plan !== null && plan.steps.length > 0;
  const said = message ?? (old ? { text: "The files or the date changed after this plan was made. Make the plan again.", bad: true } : null);
  const note = said && <p className={said.bad ? "alert" : "said"} role="status">{said.text}</p>;
  const warning = plan && stopWarning(plan, upTo);

  return (
    <section id="plan">
      <h2>The change that closes it</h2>
      <p className="hint">Each option is run on a copy of your grants, tags and masks. It is chosen only if every approved reader keeps what was approved.</p>
      <div className="row">
        <button className="main" disabled={busy} onClick={() => void make()}>{plan || message ? "Make the plan again" : "Make the plan"}</button>
        <button disabled={busy} onClick={() => void save()}>Download decision record</button>
      </div>
      {!running && note}

      {plan && plan.steps.length === 0 && plan.left.length === 0 && <p>Nothing to change in Unity Catalog for this product.</p>}

      {plan && plan.targets.map((t) => (
        <div key={t.table + t.column} className="target">
          <h3>Ways to protect <code>{short(t.table)}.{t.column}</code> ({t.categories.join(" and ")})</h3>
          <div className="scroll">
            <table className="options">
              <thead><tr><th scope="col">Option</th><th scope="col">Result</th><th scope="col">What happens when it runs</th></tr></thead>
              <tbody>
                {t.options.map((o) => (
                  <tr key={o.key} className={o.key === t.chosen ? "chosen" : ""}>
                    <th scope="row">{o.title}</th>
                    <td className={o.ok ? "good" : "bad"}>{o.key === t.chosen ? "Chosen" : o.ok ? "Works too" : "Rejected"}</td>
                    <td>{o.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ))}

      {running && (
        <>
          <h3>Statements, in this order</h3>
          <p>Now: {reads(plan.open_now)} in this product.{plan.elsewhere > 0 && ` The plan also closes ${plan.elsewhere} in other products.`}</p>
          <ol className="steps">
            {plan.steps.map((s, i) => (
              <li key={s.sql} className={i < upTo ? "" : "later"}>
                <pre>{s.sql};</pre>
                <p>{s.why} <strong>{reads(s.open)} after this step.</strong>
                  {s.cut.length > 0 && <span className="bad"> Do not stop here: {s.cut.join("; ")}.</span>}
                  {s.opened.length > 0 && <span className="bad"> Opens for a moment: {s.opened.join("; ")}.</span>}
                </p>
              </li>
            ))}
          </ol>
          {plan.next_end && <p>Review again by {plan.next_end.date}, when {plan.next_end.request} ends. A mask does not end with an approval.</p>}
          <div className="row">
            <label>
              Run up to step
              <select value={upTo} onChange={(e) => setUpTo(Number(e.target.value))}>
                {plan.steps.map((s, i) => <option key={s.sql} value={i + 1}>{i + 1} of {plan.steps.length}</option>)}
              </select>
            </label>
            <button className="main" disabled={busy} onClick={() => void run()}>Run the steps</button>
            <button disabled={busy || old} onClick={() => void late()}>Simulate a late grant</button>
            {old && <button disabled={busy} onClick={() => void make()}>Make the plan again</button>}
          </div>
          {warning && <p className="bad">{warning}</p>}
          {note}
        </>
      )}
      {plan && plan.left.length > 0 && (
        <>
          <h3>Left for a person</h3>
          <ul>{plan.left.map((l) => <li key={l}>{l}</li>)}</ul>
        </>
      )}
      <p className="hint">Steps run on the files in this page. No live metastore is touched.</p>
    </section>
  );
}
