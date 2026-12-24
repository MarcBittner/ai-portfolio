import { plural } from "./draft";
import { label } from "./Workspaces";
import type { Change, Workspace } from "./types";

const SIGN: Record<string, string> = {
  delete: "-", replace: "-/+", create: "+", update: "~", unknown: "?", forget: "x", "no-op": "→",
};
const VERB: Record<string, string> = {
  delete: "will be destroyed", replace: "must be replaced", create: "will be created",
  update: "will be updated in place", unknown: "cannot be judged here", forget: "will be dropped from state",
  "no-op": "has moved, nothing changes",
};

export function PlanView({ workspace: w, version }: { workspace: Workspace; version: string }) {
  const shown = w.changes.filter((c) => c.action !== "no-op" || c.was);
  const quiet = w.changes.length - shown.length;
  return (
    <section className="panel plan">
      <h2>{w.name} with {version} <span className={`tag ${w.level}`}>{label(w)}</span></h2>
      <p>{w.headline}</p>
      <p className="hint">{w.pickup_why}{w.pickup === "auto" ? ": its next run takes the release" : ""}.</p>
      {w.own_change && (
        <p className="hint">
          Its own moved blocks must land in the same change that raises the version. Terraform refuses them earlier.
        </p>
      )}
      {w.waiting > 0 && (
        <p className="ask">
          {plural(w.waiting, "change")} already waiting in this workspace before the release. The state and the
          published version do not match.
        </p>
      )}
      {w.errors.map((e) => <p key={e.title + e.detail} className="error"><b>Error: {e.title}.</b> {e.detail}</p>)}
      {w.unknown.map((u) => <p key={u} className="ask">Not judged: this tool does not work out {u}. Run a real plan.</p>)}
      {w.refused?.map((r) => <p key={r} className="ask">{r}.</p>)}
      <ul className="changes">{shown.map((c) => <Row key={c.address} c={c} />)}</ul>
      {quiet > 0 && <p className="hint">{plural(quiet, "object")} unchanged.</p>}
    </section>
  );
}

function Row({ c }: { c: Change }) {
  return (
    <li className={`${c.level} ${c.action}`}>
      <div className="address"><b>{SIGN[c.action]}</b> <code>{c.address}</code></div>
      <div className="verb">
        {VERB[c.action]}{c.was && <> (was <code>{c.was}</code>)</>}{c.action === "delete" && c.why && `: ${c.why}`}
      </div>
      {c.attrs.map((a) => (
        <div key={a.name} className="attr">
          <code>{a.before === "null" && a.after === "null" ? a.name : `${a.name}: ${a.before} → ${a.after}`}</code>
          {a.effect === "replace" && <em> forces replacement</em>}
          {a.why && <span> ({a.why})</span>}
        </div>
      ))}
      {c.level !== "ok" && c.outcome && <p className="outcome">{c.outcome}</p>}
      {c.advice && <p className="advice">{c.advice}</p>}
    </li>
  );
}
