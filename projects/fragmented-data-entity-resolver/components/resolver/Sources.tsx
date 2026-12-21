import type { Kind, CustomerRow, SportsRow } from "@/lib/engine/types";
import { call, useLoad } from "./api";
import { Loading } from "./ui";

export function Sources({ kind }: { kind: Kind }) {
  const { data: r, error } = useLoad(() => call<SportsRow[] | CustomerRow[]>(kind, "/api/records"), [kind]);
  if (!r) return <Loading error={error} />;
  if (kind === "sports") {
    return (
      <>
        <p className="muted">All {r.length} listings as each source holds them. Blank cells are missing in that source.</p>
        <div className="card scroll">
          <table>
            <thead><tr><th>id</th><th>name</th><th>sport</th><th>pos</th><th>class</th><th>home town</th><th>height</th><th>listed at</th><th>previous school</th></tr></thead>
            <tbody>
              {(r as SportsRow[]).map(({ raw: x }) => (
                <tr key={x.id}><td><code>{x.id}</code></td><td>{x.first} {x.last}</td><td>{x.sport}</td><td>{x.position}</td><td>{x.cls}</td><td>{x.home_town}</td><td>{x.height}</td><td>{x.school}</td><td>{x.previous_school}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </>
    );
  }
  return (
    <>
      <p className="muted">Left: what each source holds (synthetic). Right: all the linker receives. First 40 records.</p>
      <div className="card scroll">
        <table>
          <thead><tr><th>id</th><th>name</th><th>email</th><th>phone</th><th>dob</th><th>linker: email / phone / dob tokens</th></tr></thead>
          <tbody>
            {(r as CustomerRow[]).slice(0, 40).map((x) => (
              <tr key={x.raw.id}>
                <td><code>{x.raw.id}</code></td><td>{x.raw.first} {x.raw.last}</td><td>{x.raw.email}</td><td>{x.raw.phone}</td><td>{x.raw.dob}</td>
                <td><code>{x.linker.email || "–"} / {x.linker.phone || "–"} / {x.linker.dob[0] || "–"}</code></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
