import { actionsFor } from "./plan";
import { ACTIONS, Bridge, claimLink, Dots, hoursWord, num, Trend, VerdictChip } from "./parts";
import type { State } from "./store";
import type { Finding, GroupMeans } from "./types";

const HEAD: Record<Finding["verdict"], (f: Finding) => string> = {
  proven: (f) => `${hoursWord(f.claimed)} claimed, ${num(f.holds)} hold up`,
  unproven: (f) => `${hoursWord(f.claimed)} claimed, none proven`,
  costs: (f) => `${hoursWord(f.claimed)} claimed, but it costs ${hoursWord(-f.holds)}`,
  unjudged: (f) => `${hoursWord(f.claimed)} claimed, cannot be judged yet`,
};

// Small differences need more digits, or the sum below could not be repeated by hand.
const exact = (x: number) => (x < 0 ? "−" : "") + Math.abs(x).toFixed(Math.abs(x) < 1 ? 3 : 2);
const moved = (g: GroupMeans) => {
  const x = g.goodBefore - g.goodNow;
  return `${Math.abs(x).toFixed(2)} minutes ${x >= 0 ? "faster" : "slower"}`;
};

function Compare({ f, users, others }: { f: Finding; users: GroupMeans; others: GroupMeans }) {
  const one = (x: number) => x.toFixed(1);
  const lines: [string, number, number, number, number, string][] = [
    ["Minutes per item", users.minutesBefore, users.minutesNow, others.minutesBefore, others.minutesNow, ""],
    ["Items sent back", users.returnedBefore, users.returnedNow, others.returnedBefore, others.returnedNow, "%"],
    ["Minutes per finished item", users.goodBefore, users.goodNow, others.goodBefore, others.goodNow, ""],
  ];
  return (
    <>
      <div className="scroll">
        <table className="tight">
          <thead>
            <tr><th rowSpan={2}>Average per person</th><th colSpan={2} className="n">Regular users ({users.n})</th><th colSpan={2} className="n">Without AI ({others.n})</th></tr>
            <tr><th className="n">Before</th><th className="n">Now</th><th className="n">Before</th><th className="n">Now</th></tr>
          </thead>
          <tbody>
            {lines.map(([label, a, b, c, d, unit]) => (
              <tr key={label}><td>{label}</td>{[a, b, c, d].map((x, i) => <td key={i} className="n">{one(x)}{unit}</td>)}</tr>
            ))}
          </tbody>
        </table>
      </div>
      <p>
        A finished item is one that nobody sent back. Regular users got {moved(users)} per finished item, colleagues
        without AI {moved(others)}. The difference is <b>{exact(f.perItem)} minutes</b> (90% range {exact(f.perItemLow)} to {exact(f.perItemHigh)}).
        Figures are rounded here, not in the calculation. People who tried it and are not regular now are in neither group.
        Nobody was assigned to a group, so part of the difference can come from who chose to use AI.
      </p>
      <p className="sum">
        {exact(f.perItem)} minutes × {num(f.goodItems)} finished items in the last four weeks ÷ 60 = <b>{hoursWord(Math.round((f.perItem * f.goodItems) / 60) + 0)}</b>
        {f.verdict === "unproven" && ". The range includes zero, so it counts as 0."}
      </p>
      <Dots finding={f} />
    </>
  );
}

export function Detail({ f, findings, state }: { f: Finding; findings: Finding[]; state: State }) {
  const order = [...findings].sort((a, b) => b.claimed - a.claimed);
  const next = order[order.findIndex((x) => x.task === f.task) + 1];
  const actions = actionsFor(f, state.plan);
  return (
    <>
      <p className="crumb"><a href="#/claims">← All claims</a></p>
      <p className="kicker">{f.task} · {f.team} <VerdictChip verdict={f.verdict} /></p>
      <h1>{HEAD[f.verdict](f)}</h1>
      <p className="lead">{f.reason}</p>

      <div className="two">
        <section>
          <h2>From the claim to what holds up</h2>
          <Bridge steps={f.bridge} title={`Steps for ${f.task}`} />
          <p className="note">Hours every four weeks. Claimed by: {f.claims.map((c) => `${c.claim} (${num(c.hours)} h)`).join(", ")}.
            {f.claims.length > 1 && " Both claim the same items, so only the larger one goes on."}</p>
        </section>
        <section>
          <h2>Who uses it</h2>
          <ul className="people">
            <li><b>{f.regular}</b> regular users</li>
            <li><b>{f.lapsed}</b> tried it, not regular now</li>
            <li><b>{f.notStarted}</b> have not started</li>
            {f.leftOut > 0 && <li><b>{f.leftOut}</b> of these not in the check: no finished work in one of the two periods, or AI use before the start</li>}
          </ul>
          <Trend finding={f} />
        </section>
      </div>

      <section>
        <h2>The check</h2>
        {f.users && f.others && f.verdict !== "unjudged"
          ? <Compare f={f} users={f.users} others={f.others} />
          : <p>{f.reason} No averages are shown for a group this small or this early.</p>}
      </section>

      <section>
        <h2>What it means for your next four weeks</h2>
        <ul>
          {actions.map((a) => (
            <li key={a.id}>{ACTIONS[a.kind](a.people)}{a.sessions > 1 ? ` in ${a.sessions} sessions` : ""}. {a.blocked
              ? "Blocked until its connector review is done."
              : a.gains ? `Up to ${hoursWord(a.gains[a.gains.length - 1])} back for ${a.cost * a.sessions} of yours.` : `Takes ${a.cost} of your hours. No proof yet of what it brings.`}</li>
          ))}
          {!actions.length && <li>Nothing to do. Everyone who should use it already does.</li>}
        </ul>
        <p className="actions">
          <a className="button" href="#/plan">See the plan</a>
          {next && <a className="button second" href={claimLink(next.task)}>Next claim: {next.task}</a>}
        </p>
      </section>
    </>
  );
}
