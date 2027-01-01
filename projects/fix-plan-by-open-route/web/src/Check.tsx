import type { Change } from "./App";
import { applyTicket, playWeek } from "./engine/apply";
import { notReported, type Checked, type Report } from "./engine/check";
import { addDays, many, type Plan } from "./engine/plan";
import { recheck } from "./labels";
import type { State } from "./state";

const WORD = { proven: "Proven", open: "Not finished", unproven: "Not proven" };

export function CheckView({ plan, report, state, change }: { plan: Plan; report: Report | null; state: State; change: Change }) {
  const play = () => change((s) => ({ ...s, friday: { files: playWeek(s.files, plan.chosen, s.monday), played: true } }));
  const finish = (x: Checked) => change((s) => s.friday && { ...s, friday: { ...s.friday, files: applyTicket(s.friday.files, x.ticket, addDays(s.monday, 5)) } } || s);
  if (!report || !state.friday) return (
    <>
      <h2>Is the work that says done really done?</h2>
      <p>On Friday a ticket says done. An auditor, and an attacker, look at the system and not at the ticket. This screen holds each done ticket against fresh files and counts again who is within reach.</p>
      <div className="actions">
        <button className="main" onClick={play} disabled={!plan.chosen.length}>Play the week</button>
        <a className="button" href="#files">Use your own Friday files</a>
      </div>
      <p className="small">{plan.chosen.length ? `Play the week reports the ${many(plan.chosen.length, "planned ticket")} as done and edits a copy of the files the way the teams would. On purpose it leaves up to two of them half done: a port closed for IPv4 only, and a patched machine that was not scanned again.` : "There is no planned ticket to play. Give a team some hours first."}</p>
    </>
  );
  const proven = report.items.filter((x) => x.state === "proven").length;
  const { played } = state.friday;
  const planned = plan.after.customers;
  const waiting = notReported(plan, report);
  const ok = proven === report.items.length && report.after.customers <= planned;
  const order = { open: 0, unproven: 1, proven: 2 };
  return (
    <>
      <h2>{report.items.length ? `${proven} of ${report.items.length} done tickets are proven by the files` : "No ticket in the Friday files says done"}</h2>
      <p className="big"><b className={report.after.customers > planned ? "bad" : "good"}>{report.after.customers}</b> <span>customers within reach now. The plan said {planned}.</span></p>
      <p>{ok ? "The files show what the tickets say. This can go into the brief and to the auditor."
        : report.after.customers > planned ? report.items.length ? "The tickets are ahead of the systems. Until the work below is finished and seen in the files, report the higher number." : "Until the planned work is done and seen in the files, report the higher number."
          : "The number holds, but some tickets have no proof yet."}</p>
      {[...report.items].sort((a, b) => order[a.state] - order[b.state]).map((x) => (
        <article key={x.ticket.id} className={`verdict ${x.state}`}>
          <div><span className="state">{WORD[x.state]}</span> <b>{x.ticket.id}</b> {x.ticket.title}<small>{x.evidence}</small></div>
          {played && x.state !== "proven" && <button className="main" onClick={() => finish(x)}>{recheck(x)}</button>}
        </article>))}
      {waiting.length > 0 && <p>Planned, but not reported done: {waiting.map((t) => t.id).join(", ")}.</p>}
      <div className="actions">
        <a className="button" href="#brief">Write the brief</a>
        <button onClick={() => change((s) => ({ ...s, friday: null }))}>Clear the check</button>
      </div>
      {played && <p className="small">This week was played, not worked. Each button edits the Friday copy of the files, which you can read under Files. A change to the plan clears this check. The AWS exports carry no date, so the check trusts that they were taken after the work.</p>}
      {!played && <p className="small">The AWS exports carry no date, so the check trusts that they were taken after the work. Scan rows have a date, and it must be later than the day the ticket was closed.</p>}
    </>
  );
}
