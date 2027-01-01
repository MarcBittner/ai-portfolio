import { useEffect, useState } from "react";
import type { Change } from "./App";
import { buildModel } from "./engine/graph";
import { FILE_NAMES, type FileName } from "./engine/parse";
import { makePlan, showDay } from "./engine/plan";
import { hoursFor, mondayOf, read, type State } from "./state";

const SOURCE: Record<FileName, string> = {
  "instances.json": "aws ec2 describe-instances",
  "security-groups.json": "aws ec2 describe-security-groups",
  "load-balancers.json": "aws elbv2 describe-load-balancers",
  "databases.json": "aws rds describe-db-instances",
  "iam.json": "aws iam get-account-authorization-details",
  "credential-report.csv": "aws iam get-credential-report --query Content --output text | base64 -d",
  "scan.csv": "From your scanner. One row for each finding, and one row without a finding for a clean machine. gives_control is yes when the flaw lets an outsider run commands.",
  "customer-data.csv": "Your own list: where customer data is kept, and which customer groups are in it. Put a group's size after a colon.",
  "tickets.csv": "From your ticket tool. kind and target say what the work takes away: patch F-130;F-131, close-port sg-build:8080, detach-policy role/build/AssumeDeploy, require-mfa support-desk.",
};

export function FilesView({ state, change }: { state: State; change: Change }) {
  const [week, setWeek] = useState<"monday" | "friday">("monday");
  const [name, setName] = useState<FileName>("security-groups.json");
  const stored = week === "friday" && state.friday ? state.friday.files : state.files;
  const [draft, setDraft] = useState(stored);
  const [said, say] = useState<{ bad: boolean; text: string } | null>(null);
  useEffect(() => setDraft(stored), [stored]);
  const changed = FILE_NAMES.filter((n) => draft[n] !== stored[n]);

  const use = () => {
    const got = read(draft);
    if ("message" in got) { setName(got.file); say({ bad: true, text: `${got.file}: ${got.message} The plan still uses the last files that could be read.` }); return; }
    if (week === "monday") {
      const ids = new Set(got.world.tickets.map((t) => t.id));
      change((s) => ({ ...s, files: draft, friday: null, hours: hoursFor(got.world, s.hours), pins: Object.fromEntries(Object.entries(s.pins).filter(([id]) => ids.has(id))) }));
      say({ bad: false, text: "Read. The plan now uses these files." });
    } else {
      change((s) => {
        const w = read(s.files);
        const planned = s.friday?.planned ?? ("world" in w ? makePlan(w.world, buildModel(w.world), s.hours, s.pins, s.monday).after.customers : 0);
        return { ...s, friday: { files: draft, planned, played: false } };
      });
      say({ bad: false, text: "Read. Check the work now uses these files." });
    }
  };
  const pick = async (f: File | undefined) => {
    if (!f) return;
    if (f.size > 2_000_000) { say({ bad: true, text: `${f.name} is over 2 MB. Cut it down to one account and region.` }); return; }
    const text = await f.text();
    setDraft((d) => ({ ...d, [name]: text }));
    say({ bad: false, text: `${f.name} is loaded as ${name}. Press Use these files.` });
  };
  return (
    <>
      <h2>Files</h2>
      <p>Put in your own exports, or edit the sample. Everything is worked out in this tab. The page is served with a rule that stops it from sending data.</p>
      <div className="row">
        <label>Taken on
          <select value={week} onChange={(e) => { setWeek(e.target.value as typeof week); say(null); }}>
            <option value="monday">Monday, for the plan</option><option value="friday">Friday, for the check</option>
          </select></label>
        <label>File
          <select value={name} onChange={(e) => setName(e.target.value as FileName)}>{FILE_NAMES.map((n) => <option key={n} value={n}>{n}{changed.includes(n) ? " (edited)" : ""}</option>)}</select></label>
        <label>Week of the plan
          <input type="date" value={state.monday} onChange={(e) => { const d = e.target.value; if (/^20\d{2}-/.test(d)) change((s) => ({ ...s, monday: mondayOf(d) })); }} /></label>
      </div>
      {week === "friday" && !state.friday && <p className="small">There are no Friday files yet. You start from Monday's. Set finished tickets to done, with the day in done_at.</p>}
      <p className="source">{SOURCE[name].startsWith("aws") ? <>Output of <code>{SOURCE[name]}</code></> : SOURCE[name]}</p>
      <textarea aria-label={name} spellCheck={false} value={draft[name]} onChange={(e) => { const text = e.target.value; setDraft((d) => ({ ...d, [name]: text })); say(null); }} />
      <div className="actions">
        <button className="main" onClick={use}>Use these files</button>
        <label className="button">Load {name} from disk<input type="file" accept=".json,.csv,.txt" onChange={(e) => { void pick(e.target.files?.[0]); e.target.value = ""; }} /></label>
        <span>{changed.length ? `Edited and not used yet: ${changed.join(", ")}` : `In use for the week of ${showDay(state.monday)}`}</span>
      </div>
      {said && <p className={said.bad ? "alert" : "okay"} role={said.bad ? "alert" : "status"}>{said.text} {!said.bad && said.text.startsWith("Read") && <a href={week === "monday" ? "#plan" : "#check"}>{week === "monday" ? "Open the plan" : "Open the check"}</a>}</p>}
      <section>
        <h3>What the search knows and what it does not</h3>
        <ul>
          <li>It knows: security groups, internet-facing load balancers, findings that give control, instance roles, role changes, remote commands through Systems Manager, database logins in Secrets Manager, S3 reads, explicit denies, permission boundaries, MFA conditions, and roles that may rewrite their own policies.</li>
          <li>It does not read: bucket policies, key policies, organisation policies, network ACLs, load balancer targets, prefix lists, several accounts, and other ways to gain rights. A route through one of these is missed, or one that they stop is shown.</li>
          <li>A condition it cannot judge is taken as met, and the route says so.</li>
        </ul>
      </section>
    </>
  );
}
