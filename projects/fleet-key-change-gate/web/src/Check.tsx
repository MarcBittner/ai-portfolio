import { Fragment, useEffect, useMemo, useRef, useState } from "react";
import { asOf, checkPlan } from "./check";
import type { Finding, Report, Verdict } from "./types";

export const samples = [
  { id: "rename-ingest-users", text: "Rename the ingest users" },
  { id: "rename-create-before-destroy", text: "The same, with create_before_destroy" },
  { id: "tag-ingest-users", text: "Add a tag to the ingest users" },
  { id: "rotate-report-password", text: "Change a password only the cluster reads" },
  { id: "safe-step-1-add", text: "Safe order, step 1: add the new keys" },
  { id: "safe-step-2-remove", text: "Safe order, step 2: remove the old keys, too early" },
];

const words: Record<Verdict, { sign: string; text: string }> = {
  refuse: { sign: "✕", text: "Refused" },
  confirm: { sign: "?", text: "Confirm first" },
  pass: { sign: "✓", text: "Passed" },
};

export function Mark({ verdict }: { verdict: Verdict }) {
  return <span className={`mark-${verdict}`}><b aria-hidden>{words[verdict].sign}</b> {words[verdict].text}</span>;
}

/** Lets a long resource name break after a dot or an underscore. */
function Soft({ text }: { text: string }) {
  return <>{text.split(/(?<=[._])/).map((part, i) => <Fragment key={i}>{i > 0 && <wbr />}{part}</Fragment>)}</>;
}

const text = async (path: string) => {
  const res = await fetch(path);
  if (!res.ok) throw new Error(`${path} could not be loaded.`);
  return res.text();
};

export function Check({ open, setOpen, sample, setSample, onShow }: {
  open: string | null; setOpen(address: string | null): void; sample: string; setSample(id: string): void; onShow(): void;
}) {
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState("");
  const [own, setOwn] = useState<{ plan?: File; fleet?: File }>({});
  const [showOwn, setShowOwn] = useState(false);
  const turn = useRef(0);

  useEffect(() => {
    const mine = ++turn.current;
    const run = async () => {
      const usesOwn = sample === "own";
      if (usesOwn && !own.plan) return;
      const fleet = own.fleet && usesOwn ? await own.fleet.text() : await text("/plans/fleet.csv");
      const plan = usesOwn ? await own.plan!.text() : await text(`/plans/${sample}.plan.json`);
      // The sample list is judged as of its own day. A visitor's list is judged as of now, like in CI.
      const now = usesOwn && own.fleet ? new Date().toISOString() : (asOf(fleet) ?? new Date().toISOString());
      const r = await checkPlan(plan, fleet, now);
      if (mine === turn.current) {
        setReport(r);
        setError("");
      }
    };
    run().catch((e: Error) => {
      if (mine !== turn.current) return;
      setReport(null);
      setError(e.message);
    });
  }, [sample, own]);

  const finding = report?.findings.find((f) => f.address === open) ?? null;

  return (
    <section id="check" className="two">
      <div>
        <div className="row">
          <label className="grow">Plan
            <select value={sample} onChange={(e) => { setOpen(null); setSample(e.target.value); }}>
              {samples.map((s) => <option key={s.id} value={s.id}>{s.id}.plan.json: {s.text}</option>)}
              {own.plan && <option value="own">{own.plan.name} (yours)</option>}
            </select>
          </label>
        </div>
        {error && <p className="error" role="alert">{error}</p>}
        {!report && !error && <p className="muted">Checking the plan in this tab…</p>}
        {report && (
          <div className={`verdict v-${report.verdict}`} role="status">
            <Mark verdict={report.verdict} />
            <p id="verdict">{report.sentence}</p>
          </div>
        )}
        {report && sample === "own" && !own.fleet && <p className="note" id="no-list">Judged against the sample fleet list, because you gave none. Add your own list below to get an answer about your sensors.</p>}
        <div className="row">
          <button className="main" onClick={onShow}>Show me on the live fleet</button>
          <button aria-expanded={showOwn} onClick={() => setShowOwn(!showOwn)}>Check your own plan</button>
          <span className="muted">Checked in this tab. Not uploaded.</span>
        </div>
        {showOwn && <Own own={own} pick={(o) => { setOwn(o); if (o.plan) { setOpen(null); setSample("own"); } }} />}
        {report && <>
          <h3>What the plan changes</h3>
          <div className="scroll cards">
            <table>
              <thead><tr><th>Resource</th><th>Action</th><th>Why</th><th>Who uses it</th><th>Can they get the new one by themselves?</th></tr></thead>
              <tbody>
                {report.changes.map((c) => (
                  <tr key={c.block + c.action}>
                    <td><code><Soft text={c.block} /></code>{c.count > 1 && <span className="muted"> × {c.count}</span>}<div className="small"><Mark verdict={c.verdict} /></div></td>
                    <td data-label="Action">{c.action}</td><td data-label="Why">{c.why}</td><td data-label="Who uses it" className="any"><Soft text={c.used_by} /></td><td data-label="New one by themselves?">{c.can_renew}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {report.notes.map((n) => <p key={n} className="note">{n}</p>)}
          {report.steps.length > 0 && <>
            <h3>The safe order</h3>
            <ol className="steps">{report.steps.map((s) => <li key={s.title}><b>{s.title}.</b> {s.text}</li>)}</ol>
          </>}
          {sample !== "own" && <p className="muted small">The sample plans were made with Terraform {report.terraform_version} and the public AWS provider, offline and with invented credentials. <a href={`/plans/${sample}.plan.json`} download>Plan file</a> · <a href="/plans/fleet.csv" download>Fleet list</a></p>}
        </>}
      </div>
      <div>
        {report && <Resources findings={report.findings} finding={finding} setOpen={setOpen} />}
      </div>
    </section>
  );
}

function Own({ own, pick }: { own: { plan?: File; fleet?: File }; pick(o: { plan?: File; fleet?: File }): void }) {
  return (
    <div className="own">
      <label>Plan as JSON, from <code>terraform show -json</code>
        <input type="file" accept=".json,application/json" onChange={(e) => pick({ ...own, plan: e.target.files?.[0] ?? own.plan })} />
      </label>
      <label>Fleet list as CSV (without one, the sample list is used)
        <input type="file" accept=".csv,text/csv" onChange={(e) => pick({ ...own, fleet: e.target.files?.[0] })} />
      </label>
      <p className="muted small">The same Go code as the command line runs here as WebAssembly. Your browser's network panel shows that no request carries the file. <a href="/plans/fleet.csv" download>See the columns of the fleet list</a>.</p>
    </div>
  );
}

function Resources({ findings, finding, setOpen }: { findings: Finding[]; finding: Finding | null; setOpen(a: string | null): void }) {
  const groups = useMemo(() => {
    const out = new Map<string, Finding[]>();
    for (const f of findings) {
      const customers = [...new Set(f.sensors.concat(f.proven).map((s) => s.customer))];
      const name = customers.length === 1 ? customers[0] : customers.length > 1 ? "Several customers" : "No sensor";
      out.set(name, [...(out.get(name) ?? []), f]);
    }
    return [...out.entries()];
  }, [findings]);
  if (findings.length === 0) return <><h2>Resources with a login</h2><p>The plan replaces or removes no login, so there is nothing to follow.</p></>;
  return <>
    {finding ? <Chain f={finding} close={() => setOpen(null)} /> : <><h2>Follow one resource</h2><p>Open a resource to see why Terraform touches it and which line of the plan says so.</p></>}
    {groups.map(([name, list]) => (
      <div key={name} className="group">
        <h4>{name} <span className="muted">{list.length}</span></h4>
        <div className="chips">
          {list.map((f) => (
            <button key={f.address} className={`chip c-${f.verdict}`} aria-pressed={finding === f} title={f.address} onClick={() => setOpen(finding === f ? null : f.address)}>
              {f.sensors.concat(f.proven)[0]?.sensor ?? f.address}{duplicate(list, f) && <small> {f.type.replace("aws_iam_", "")}</small>}
            </button>
          ))}
        </div>
      </div>
    ))}
  </>;
}

const duplicate = (list: Finding[], f: Finding) => list.some((o) => o !== f && o.sensors[0] && o.sensors[0].sensor === f.sensors[0]?.sensor);

function Chain({ f, close }: { f: Finding; close(): void }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const top = box.current?.getBoundingClientRect().top ?? 0;
    if (top < 0 || top > innerHeight * 0.7) box.current?.scrollIntoView();
  }, [f.address]);
  return (
    <div className="chain" id="chain" ref={box}>
      <div className="row"><h2 className="grow"><code>{f.address}</code></h2><button onClick={close}>Close</button></div>
      <p><Mark verdict={f.verdict} /> {f.reason}</p>
      <ol>
        {[...f.chain].reverse().map((l) => (
          <li key={l.address}>
            <code>{l.address}</code> <span className="tag">{l.action}</span>
            {l.attribute && l.from !== undefined && <div className="diff"><code>{l.attribute}</code>: <del>{l.from}</del> → <ins>{l.to}</ins></div>}
            <div>{l.text}</div>
            <div className="muted small">Plan file, line {l.plan_line}: <code>{l.plan_path}</code></div>
          </li>
        ))}
        {f.sensors.map((s) => (
          <li key={s.sensor}><b>{s.sensor}</b>, {s.customer}, logs in with <code>{s.uses}</code>. {s.reason}</li>
        ))}
        {f.proven.map((s) => (
          <li key={s.sensor}><b>{s.sensor}</b>, {s.customer}, no longer needs <code>{s.uses}</code>. {s.reason}</li>
        ))}
      </ol>
      {f.restarted.length > 0 && <p className="muted">Also read by {f.restarted.join(", ")}. This apply updates it as well, so it gets the new value.</p>}
      {f.not_restarted.length > 0 && <p className="note">Also read by {f.not_restarted.join(", ")}. This apply does not touch it.</p>}
    </div>
  );
}
