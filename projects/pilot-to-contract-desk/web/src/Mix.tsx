import type { Answer } from "./types.ts";
import { carries, percent } from "./words.ts";

/** Two bars on one scale show the same four kinds of case, once as tested and once as the client has them. */
export function Mix({ a }: { a: Answer }) {
  const strip = (title: string, share: (k: Answer["kinds"][number]) => number, rate: string) => (
    <div className="strip">
      <p><b>{title}</b> <span>{rate}</span></p>
      <div aria-hidden="true">
        {a.kinds.map((k, i) => share(k) > 0 && <i key={k.name} className={`k${i % 8}`} style={{ width: `${share(k) * 100}%` }}>{share(k) >= 0.09 && percent(share(k))}</i>)}
      </div>
    </div>
  );
  return (
    <section>
      <h2>{carries(a) ? "The pilot's cases and the client's" : "Why the pilot number does not carry over"}</h2>
      {strip("The pilot's cases", (k) => k.pilot_share, `${a.draft.pilot_right} of ${a.draft.cases} right, ${percent(a.draft.pilot_right / a.draft.cases)}`)}
      {strip("The client's cases in a month", (k) => k.share, a.draft.mix_right === null ? "" : `the same rates at this mix, ${percent(a.draft.mix_right)}`)}
      <div className="scroll">
        <table className="stack">
          <thead><tr><th>Kind of case</th><th>In the pilot</th><th>At the client</th><th>"{a.draft.design}" was right</th></tr></thead>
          <tbody>
            {a.kinds.map((k, i) => (
              <tr key={k.name}>
                <th scope="row"><i className={`key k${i % 8}`} />{k.name}</th>
                <td data-label="In the pilot">{k.cases} cases, {percent(k.pilot_share)}</td>
                <td data-label="At the client">{k.monthly.toLocaleString("en-US")} a month, {percent(k.share)}</td>
                <td data-label={`"${a.draft.design}" was right`}><span>{k.draft_cases ? <><b>{percent(k.draft_right / k.draft_cases)}</b> ({k.draft_right} of {k.draft_cases})</> : "not tested"}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
