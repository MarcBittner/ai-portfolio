import type { Best, Report, Work, Workspace } from "./types";
import { many } from "./view";

interface Props { work: Work; report: Report; left: Best["left_out"]; edit: (c: Partial<Workspace>) => void; toggle: (id: string) => void }

const amount = (s: string) => Math.min(200, Math.max(0, Number(s) || 0));

export function Changes({ work, report, left, edit, toggle }: Props) {
  const ws = work.workspace;
  const set = (id: string, c: object) => edit({ changes: ws.changes.map((x) => (x.id === id ? { ...x, ...c } : x)) });
  const add = () => {
    let n = 101;
    while (ws.changes.some((c) => c.id === `CR-${n}`)) n++;
    edit({ changes: [...ws.changes, { id: `CR-${n}`, title: "New change", owner: Object.keys(ws.admins)[0] ?? "Admin", asked_by: "", hours: 1, saves: 1, deletes: [], replaces: [], files: {} }] });
  };
  return (
    <section className="changes">
      <div className="card">
        <h2>Requests for Thursday</h2>
        <ul>
          {ws.changes.map((c) => {
            const on = work.included.includes(c.id), breaks = report.issues.filter((i) => i.changes.includes(c.id)).length, why = left.find((x) => x.id === c.id)?.why;
            const size = Object.keys(c.files).length + c.deletes.length;
            return (
              <li key={c.id} className={on ? "" : "off"}>
                <label className="pick"><input type="checkbox" checked={on} onChange={() => toggle(c.id)} /><span><b>{c.title}</b><small>{c.id}, {c.owner}{c.asked_by && `, for ${c.asked_by.toLowerCase()}`}</small></span></label>
                <div className="nums">
                  <label>Hours left <input type="number" min={0} max={200} step={0.5} value={c.hours} onChange={(e) => set(c.id, { hours: amount(e.target.value) })} /></label>
                  <label>Saves a week <input type="number" min={0} max={200} step={0.5} value={c.saves} onChange={(e) => set(c.id, { saves: amount(e.target.value) })} /></label>
                </div>
                <p className={`state ${on ? (breaks ? "bad" : size ? "ok" : "") : ""}`}>{on ? (!size ? "Has no files yet. Add them below." : breaks ? `Part of ${many(breaks, "problem")}` : "No problem found") : (why ?? "Not in this release")}</p>
              </li>
            );
          })}
        </ul>
        {ws.changes.length < 8 && <button onClick={add}>Add a change</button>}
      </div>
      <div className="card">
        <h2>Hours until Thursday</h2>
        <ul className="hours">
          {Object.entries(report.hours).map(([n, h]) => (
            <li key={n}>
              <div className="row between"><b>{n}</b><label>{h.used} of <input type="number" aria-label={`Hours ${n} has`} min={0} max={200} step={0.5} value={ws.admins[n] ?? 0} onChange={(e) => edit({ admins: { ...ws.admins, [n]: amount(e.target.value) } })} /> hours</label></div>
              <div className="bar"><i style={{ width: `${Math.min(100, h.has ? (h.used / h.has) * 100 : h.used ? 100 : 0)}%` }} className={h.used > h.has ? "over" : ""} /></div>
              {h.used > h.has && <p className="state bad">{h.used - h.has} hours too many</p>}
            </li>
          ))}
        </ul>
        <p className="quietline">This release saves the business {many(report.saves, "hour")} a week. A fix counts as half an hour, combining two versions of a file as one hour.</p>
      </div>
    </section>
  );
}
