import type { Kind, AuditEntry } from "@/lib/engine/types";
import { call, useLoad } from "./api";
import { Loading } from "./ui";

export function Audit({ kind }: { kind: Kind }) {
  const { data, error } = useLoad(() => call<AuditEntry[]>(kind, "/api/audit"), [kind]);
  if (!data) return <Loading error={error} />;
  if (!data.length) return <p className="muted">No decisions yet.</p>;
  return (
    <div className="card scroll">
      <table>
        <thead><tr><th>time (UTC)</th><th>pair</th><th>decision</th><th>proposal</th><th>overrode</th></tr></thead>
        <tbody>
          {data.map((x, i) => (
            <tr key={i}>
              <td>{x.t}</td><td><code>{x.pair.join(" ↔ ")}</code></td><td>{x.verdict}</td>
              <td>{x.proposal} <span className="muted">{x.proposal_label}</span></td><td>{x.overrode_proposal ? "yes" : "no"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
