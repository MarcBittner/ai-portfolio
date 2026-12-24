import { useState } from "react";
import type { Edit } from "./App";
import { NETWORK_LANE } from "./evidence";
import type { CertificateValue, Plan } from "./plan";
import { byLane, money } from "./text";
import type { Data, Person } from "./types";

export function People({ data, plan, certificates, edit }: { data: Data; plan: Plan; certificates: CertificateValue[] | null; edit: Edit }) {
  const [errors, setErrors] = useState<string[]>([]);
  const lanes = [...new Set([...data.parts.map((p) => p.lane), NETWORK_LANE])].sort();
  const short = (id: string) => data.gates.find((g) => g.id === id)?.name.split(",")[0] ?? "";
  const change = (p: Person, label: string, more: Partial<Person>) =>
    setErrors(edit(label, { ...data, people: data.people.map((x) => (x === p ? { ...x, ...more } : x)) }));
  const status = (p: Person, lane: string) => (p.certified.some((c) => c.lane === lane) ? "certified" : p.training.includes(lane) ? "training" : "");
  const setStatus = (p: Person, lane: string, to: string) => change(p, `${p.id} is ${to === "certified" ? `certified for ${lane} from today` : to === "training" ? `in training for ${lane}` : `out of the ${lane} lane`}.`, {
    certified: [...p.certified.filter((c) => c.lane !== lane), ...(to === "certified" ? [{ lane, since: data.today }] : [])],
    training: [...p.training.filter((l) => l !== lane), ...(to === "training" ? [lane] : [])],
  });

  return (
    <>
      <div className="ask">
        <h1>Who goes where until the gates are through?</h1>
        <p>Each person is placed at one site. A test needs somebody certified on site to run it. A trainee works at part pace, and only beside a certified person. Somebody who holds a certificate works only in the lanes they are certified for. The plan finds the cheapest placement. Overrule it under <b>Send to</b>.</p>
      </div>
      {errors.map((e) => <p className="warn" role="alert" key={e}>{e}</p>)}
      <div className="scroll"><table className="people stack">
        <thead><tr><th>Person</th><th>Send to</th><th>Works on</th>{lanes.map((l) => <th key={l}>{l}</th>)}</tr></thead>
        <tbody>{plan.people.map(({ person: p, at, travels, work }) => (
          <tr key={p.id}>
            <td><b>{p.id}</b><small>{p.home ? `based at ${short(p.home)}` : "no fixed site"}, {p.hours} h a day</small></td>
            <td data-label="Send to"><select aria-label={`Send ${p.id} to`} value={p.sendTo} onChange={(e) => change(p, e.target.value ? `${p.id} is sent to ${short(e.target.value)}.` : `${p.id} is placed by the plan again.`, { sendTo: e.target.value })}>
              <option value="">Plan decides: {at ? short(at) : "not needed"}</option>
              {data.gates.map((g) => <option key={g.id} value={g.id}>{short(g.id)}</option>)}
            </select>{travels && <small>travels</small>}</td>
            <td data-label="Works on">{byLane(work) || (at ? "on site, no open work" : "free")}</td>
            {lanes.map((l) => <td key={l} data-label={l}><select aria-label={`${p.id}, ${l}`} className={status(p, l) || "none"} value={status(p, l)} onChange={(e) => setStatus(p, l, e.target.value)}>
              <option value="">no</option><option value="training">training</option><option value="certified">certified</option>
            </select></td>)}
          </tr>))}</tbody>
      </table></div>
      <section className="panel">
        <h2>Which certificate would help most</h2>
        <p>This is what the week would save if one trainee held one more certificate today. It says where to put training time. It does not say that the person is ready: that is your judgement. Checks they signed before today stay unproven.</p>
        {!certificates ? <p className="hint">Working it out.</p> : certificates.length ? (
          <ul className="worth">{certificates.map((c) => <li key={c.person + c.lane}><b>{money(c.saves)}</b> {c.person}, {c.lane}</li>)}</ul>
        ) : <p>No single certificate makes this week cheaper.</p>}
      </section>
    </>
  );
}
