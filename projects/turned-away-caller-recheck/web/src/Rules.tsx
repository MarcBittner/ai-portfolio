import type { Notice, Setup } from "./api";
import { day } from "./store";

const time = (n: Notice) => (n.days ? `${n.days} days` : `${n.months} months`);
const years = (n: number) => (n === 1 ? "1 year" : `${n} years`);

export function Rules({ setup }: { setup: Setup }) {
  return (
    <>
      <h1>The deadline rules this check uses</h1>
      <p className="note">Vehicle crashes and falls in six states. Each entry names its source. No lawyer has checked the table yet. One must do so before real use, and own it after. Everything outside it goes to a lawyer.</p>
      <div className="scroll"><table className="cards">
        <thead><tr><th>State</th><th>Time to file suit</th><th>Hurt before 18</th><th>Notice when a public body owned it</th><th>Caller's share of blame that ends it</th></tr></thead>
        <tbody>{Object.entries(setup.rules).map(([k, r]) => (
          <tr key={k}>
            <td><b>{r.name}</b></td>
            <td data-label="Time to file suit">{years(r.suit_years)}<small>{r.suit_cite}</small>
              {r.older_rule && <><br />{years(r.older_rule.years)} if hurt by {day(r.older_rule.through)}</>}
              {r.ticket_years && <><br />After a crash, {r.ticket_note}<small>{r.ticket_cite}</small></>}</td>
            <td data-label="Hurt before 18">{r.minor === "tolled" ? "Clock starts on the 18th birthday" : "A lawyer reads it once the time is up"}<small>{r.minor_cite}</small></td>
            <td data-label="Notice when a public body owned it">{Object.entries(r.public).map(([who, n]) => <div key={who}>{who[0].toUpperCase() + who.slice(1)}: {time(n)}{n.suit ? " to file suit" : ""}<small>{n.cite}</small>
              {n.may_be_shorter && <small>{n.may_be_shorter}</small>}</div>)}{r.public_note && `${r.public_note} A lawyer reads those calls.`}</td>
            <td data-label="Caller's share of blame that ends it">{r.fault_bar === null ? "None" : r.fault_bar === 50 ? "50 percent or more" : "More than 50 percent"}<small>{r.fault_cite}</small></td>
          </tr>))}</tbody>
      </table></div>
      <h2>What it does not know</h2>
      <ul className="plain">
        <li>Deaths, medical care, work injuries, care homes, products, dog bites and assaults. A lawyer reads those calls.</li>
        <li>Injuries found late, defendants who left the state, and other things that move a deadline. A turn-down that stands can still be wrong for one of these.</li>
        <li>Court holidays. A deadline on a weekend is shown as that day, not the next working day.</li>
      </ul>
    </>
  );
}
