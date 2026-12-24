import { useState } from "react";
import { exportPlan, type Import, LIMIT, readChanges, readReviews } from "./importers";
import type { Plan } from "./model";

const GH = "gh pr list --limit 200 --json number,title,author,additions,deletions,labels,createdAt,isDraft";

export function OwnData({ plan, load }: { plan: Plan; load: (p: Plan) => void }) {
  const [raw, setRaw] = useState(""), [newTeam, setNewTeam] = useState(true);
  const [said, setSaid] = useState<Import | null>(null);
  const take = (r: Import) => { setSaid(r); if (r.ok) load(r.plan); };
  const open = async (f: File | undefined) => {
    if (!f) return;
    if (f.size > LIMIT.bytes) { setSaid({ ok: false, errors: ["That file is more than 500 KB"] }); return; }
    setRaw(await f.text());
    setSaid(null);
  };
  return (
    <>
      <p>Paste the output of <code>{GH}</code>. Labels such as <code>area:Search</code>, <code>risk:high</code>, <code>promise:Faster search</code> and <code>evidence:tests</code> are read.</p>
      <p>Or paste a CSV with the columns <code>id,title,author,area,risk,lines</code> and, if you have them, <code>promise,missing,waited</code>. For last week's reviews: <code>reviewer,change,area,risk,lines,minutes,escaped</code>. A saved plan works too.</p>
      <textarea aria-label="Your data" rows={7} value={raw} onChange={(e) => setRaw(e.target.value)} spellCheck={false}
        placeholder={"id,title,author,area,risk,lines,promise,missing,waited\n51,Search by postcode,Lena,Search,high,220,Faster search,tests+run,3"} />
      <div className="row">
        <input type="file" aria-label="Open a CSV, JSON or text file" accept=".csv,.json,.txt" onChange={(e) => { void open(e.target.files?.[0]); e.target.value = ""; }} />
        <label><input type="checkbox" checked={newTeam} onChange={(e) => setNewTeam(e.target.checked)} />Start with a new team</label>
      </div>
      <div className="row">
        <button className="main" onClick={() => take(readChanges(raw, plan, newTeam))}>Load as open changes</button>
        <button onClick={() => take(readReviews(raw, plan))}>Load as last week's reviews</button>
        <button onClick={() => { setRaw(exportPlan(plan)); setSaid(null); }}>Show current plan as text</button>
      </div>
      <div role="status">
        {said?.ok && <div className="ok-box"><b>Loaded.</b> <a href="#promises">See which promises hold</a>{said.notes.map((n) => <p key={n}>{n}</p>)}</div>}
        {said && !said.ok && <div className="bad-box"><b>Nothing was changed.</b><ul>{said.errors.slice(0, 12).map((e) => <li key={e}>{e}</li>)}</ul>{said.errors.length > 12 && <p>and {said.errors.length - 12} more</p>}</div>}
      </div>
      <p className="quiet">Your data stays in this browser. The one exception: Draft an opener sends that person's name and the numbers shown.</p>
    </>
  );
}
