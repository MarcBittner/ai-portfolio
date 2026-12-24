import type { Commit } from "./App";
import type { Overview, System, Workspace } from "./types";
import { fmt, newSystem, plural, usd } from "./view";

type Props = { ws: Workspace; view: Overview; commit: Commit; open: (t: string | System) => void };

const STATE = { ends: "", renews: "Would renew", bridged: "On an extension", gap: "Sites at risk" };

export function SideBySide({ ws, view, commit, open }: Props) {
  const find = (id: string) => ws.systems.find((s) => s.id === id)!;

  const choose = (job: string, id: string) =>
    commit((now) => ({ set: { decisions: { ...without(now.decisions, job), [job]: id } } }));

  const tool = (s: System, survivor: string) => {
    const it = view.items[s.id];
    const used = view.people[s.id];
    const flags = [!s.mfa && "no MFA", s.patient_data && !s.baa && "patient data, no BAA"].filter(Boolean) as string[];
    return (
      <div className={`tool ${it ? "going" : "staying"}`} key={s.id}>
        <button className="link" onClick={() => open(s.id)}>{s.name}</button>
        <span>
          {usd(s.annual_cost)} a year, {plural(used, "person", "people")}
          {ws.sign_ins?.systems[s.id] ? " signed in" : " on the contract"}
        </span>
        {flags.map((f) => <b key={f}>{f}</b>)}
        {it && s.status === "off" && <span>Off</span>}
        {it && s.status !== "off" && (
          <span>
            Off {fmt(it.off)}, contract ends {fmt(it.contract_end)}{" "}
            {STATE[it.outcome] && <b className={it.outcome}>{STATE[it.outcome]}</b>}
          </span>
        )}
        {!it && survivor === s.id && s.notice === "sent" && <b>notice is sent, but it is meant to stay</b>}
      </div>
    );
  };

  return (
    <section>
      <h2>Side by side</h2>
      <p>Change a survivor and the order, the letters and the cost are worked out again. Click a tool to edit it.</p>
      <div className="scroll">
        <table className="pairs">
          <thead>
            <tr><th>Job</th><th>{ws.name_a}</th><th>{ws.name_b}</th><th>Survives</th></tr>
          </thead>
          <tbody>
            {view.choices.map((c) => {
              const members = c.systems.map(find);
              const inUse = members.filter((s) => s.status !== "off");
              return (
                <tr key={c.function}>
                  <th scope="row">{c.function}</th>
                  {(["A", "B"] as const).map((side) => (
                    <td key={side} data-label={side === "A" ? ws.name_a : ws.name_b}>
                      {members.filter((s) => s.side === side).map((s) => tool(s, c.survivor))}
                      {!members.some((s) => s.side === side) && <span className="none">none</span>}
                    </td>
                  ))}
                  <td className="survivor" data-label="Survives">
                    {inUse.length > 1 && (
                      <select aria-label={`Survivor for ${c.function}`} value={c.survivor}
                        onChange={(e) => choose(c.function, e.target.value)}>
                        {inUse.map((s) => (
                          <option key={s.id} value={s.id}>{s.name}{s.id === c.recommended ? " (advised)" : ""}</option>
                        ))}
                        <option value="keep-all">Keep both for now</option>
                      </select>
                    )}
                    <p>{c.overridden && `Set by hand. The advice is ${find(c.recommended).name}: `}{c.reason}</p>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <button onClick={() => open(newSystem(ws))}>Add a tool</button>
    </section>
  );
}

function without(decisions: Record<string, string>, fn: string) {
  return Object.fromEntries(Object.entries(decisions).filter(([k]) => k.toLowerCase() !== fn.toLowerCase()));
}
