import { totals } from "./rules";
import { Bridge, claimLink, hoursWord, num, NumberField, VerdictChip } from "./parts";
import type { State } from "./store";
import type { Finding } from "./types";

export function Claims({ state, findings, set }: { state: State; findings: Finding[]; set: (s: Partial<State>) => void }) {
  const t = totals(findings);
  const rows = [...findings].sort((a, b) => b.claimed - a.claimed);
  const lost = findings.filter((f) => f.holds < 0).reduce((a, f) => a + f.holds, 0);
  return (
    <>
      <h1>Teams say AI saves them {hoursWord(t.claimed)} every four weeks. {t.holds > 0 ? `${num(t.holds)} hold up.` : "Nothing is left after the check."}</h1>
      <p className="lead">
        For the person who runs AI training and the assistant accounts in a company. Each team’s claim is checked against
        its own work log. Then your next training hours go where AI is proven to help.
      </p>
      <p className="actions">
        <a className="button" href={claimLink(rows[0].task)}>Check the largest claim</a>
        <a className="button second" href="#/plan">Plan my next four weeks</a>
      </p>

      <section>
        <h2>Where the claimed hours went</h2>
        <Bridge steps={t.bridge.filter((b, i) => i === 0 || i === t.bridge.length - 1 || b.hours !== 0)} title="From claimed hours to hours that hold up" />
        <p className="note">
          Likely range {num(t.low)} to {hoursWord(t.high)}, if every range below lands at its low or its high end.
          {lost < 0 && ` The total already takes off ${hoursWord(-lost)} that AI costs some teams.`}
        </p>
      </section>

      <section>
        <h2>Claims, largest first</h2>
        <fieldset className="bar">
          <legend>What counts as a regular user</legend>
          <NumberField label="AI on at least this share of items" unit="%" limit="share" value={state.standard.share}
            onChange={(share) => set({ standard: { ...state.standard, share } })} />
          <NumberField label="In at least this many of the last 4 weeks" unit="weeks" limit="weeks" value={state.standard.weeks}
            onChange={(weeks) => set({ standard: { ...state.standard, weeks } })} />
          <p className="note">Raise the bar and watch which claims still stand.</p>
        </fieldset>
        <div className="scroll">
          <table className="stack">
            <thead><tr><th>Work</th><th className="n">Claimed</th><th className="n">Holds up</th><th>Result</th><th className="n">Regular users</th><th>Why</th></tr></thead>
            <tbody>
              {rows.map((f) => (
                <tr key={f.task}>
                  <td className="wide"><a href={claimLink(f.task)}>{f.task}</a><br /><small>{f.team}</small></td>
                  <td className="n" data-label="Claimed">{num(f.claimed)} h</td>
                  <td className="n" data-label="Holds up"><b>{num(f.holds)} h</b>{f.holds !== 0 && <><br /><small>{num(f.low)} to {num(f.high)}</small></>}</td>
                  <td data-label="Result"><VerdictChip verdict={f.verdict} /></td>
                  <td className="n" data-label="Regular users">{f.regular} of {f.regular + f.lapsed + f.notStarted}</td>
                  <td className="wide why">{f.reason}{f.connector === "open" && " Connector still in review."}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
