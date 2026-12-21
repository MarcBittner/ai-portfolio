import type { Kind, EntityView } from "@/lib/engine/types";
import { call, useLoad } from "./api";
import { Loading } from "./ui";

export function Entities({ kind }: { kind: Kind }) {
  const { data, error } = useLoad(async () => (await call<EntityView[]>(kind, "/api/entities")).sort((a, b) => b.size - a.size), [kind]);
  if (!data) return <Loading error={error} />;
  return (
    <>
      <p className="muted">
        {data.length} {kind === "sports" ? "athletes found in more than one source. Every field names the listing it came from." : "multi-record entities. Values are masked: the review view never shows full personal data."}
      </p>
      {data.map((e) => (
        <div className="card" key={e.id}>
          <div className="row"><b>{e.id}</b><span className="pill">{e.size} records · {e.sources.join(" + ")}</span></div>
          <table>
            <thead><tr><th>field</th><th>value</th><th>taken from</th></tr></thead>
            <tbody>
              {Object.entries(e.golden).map(([k, v]) => (
                <tr key={k}><td>{k}</td><td>{v.value}</td><td><code>{v.from}</code> <span className="muted">{v.source}</span></td></tr>
              ))}
            </tbody>
          </table>
          <p className="muted" style={{ marginBottom: 0 }}>
            links: {e.links.map((l, i) => <span key={i}>{i ? " · " : ""}<code>{l.pair.join("↔")}</code> {l.rule}</span>)}
          </p>
        </div>
      ))}
    </>
  );
}
