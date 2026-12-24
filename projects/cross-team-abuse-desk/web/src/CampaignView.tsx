import { useEffect, useState } from "react";
import { api } from "./api";
import type { Campaign, Replay } from "./model";

type Props = { campaign: Campaign; teams: Record<string, string>; reload: () => Promise<void> };

export function CampaignView({ campaign: c, teams, reload }: Props) {
  const [option, setOption] = useState(c.chosen ?? "own");
  const [reason, setReason] = useState("");
  const [limit, setLimit] = useState(c.closedLimit ?? c.control.start);
  const [replay, setReplay] = useState<Replay | null>(null);
  const [error, setError] = useState({ response: "", fix: "" });
  const preview = c.options.find((o) => o.key === option) ?? c.options[0];

  useEffect(() => {
    let live = true;
    api<Replay>(`/api/campaigns/${c.id}/replay?limit=${limit}`)
      .then((r) => live && setReplay(r))
      .catch((e: Error) => live && setError((x) => ({ ...x, fix: e.message })));
    return () => { live = false; };
  }, [c.id, limit]);

  async function send(part: "response" | "fix", path: string, body: unknown) {
    setError({ response: "", fix: "" });
    try {
      await api(path, body);
      await reload();
    } catch (e) {
      setError((x) => ({ ...x, [part]: (e as Error).message }));
    }
  }

  return (
    <section>
      <h2>{c.title}</h2>
      <p>{c.summary} <span className={`tag ${c.risk.level}`}>Risk: {c.risk.level}</span></p>

      <h3>1. What each team can see</h3>
      <div className="scroll">
        <table className="accounts">
          <thead>
            <tr><th>Account</th>{Object.values(teams).map((t) => <th key={t}>{t}</th>)}<th>Device</th><th>Card</th><th>Network</th><th>Under this choice</th></tr>
          </thead>
          <tbody>
            {c.accounts.map((a) => {
              const hit = preview.restricted.includes(a.name);
              return (
                <tr key={a.name} className={hit ? (a.genuine ? "wrong" : "caught") : !a.genuine ? "missed" : ""}>
                  <td>{a.name}</td>
                  {Object.keys(teams).map((t) => <td key={t} className="flag">{a.flags[t] ?? ""}</td>)}
                  <td>{a.device}</td><td>{a.card ?? "none"}</td><td>{a.network.replace("net-", "")}</td>
                  <td>{hit ? (a.genuine ? "Genuine member restricted" : "Attacker restricted") : a.genuine ? "Genuine, untouched" : "Attacker missed"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <h3>2. Contain it now</h3>
      <div className="scroll">
        <table>
          <thead><tr><th>Response</th><th>Attackers stopped</th><th>Genuine members restricted</th></tr></thead>
          <tbody>
            {c.options.map((o) => (
              <tr key={o.key} className={o.key === option ? "picked" : ""}>
                <td><label><input type="radio" name="option" checked={o.key === option} onChange={() => setOption(o.key)} /> {o.label}</label></td>
                <td>{o.stopped} of {o.attackers}</td>
                <td>{o.genuineHit}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="row">
        <label className="grow">Reason for this response <input value={reason} maxLength={300} onChange={(e) => setReason(e.target.value)} placeholder="Why this trade-off" /></label>
        <button onClick={() => send("response", `/api/campaigns/${c.id}/response`, { option, reason })}>Apply response</button>
      </div>
      {c.chosen && <p className="done">Applied: {c.options.find((o) => o.key === c.chosen)?.label}.</p>}
      {error.response && <p className="error" role="alert">{error.response}</p>}

      <h3>3. Close the whole weakness</h3>
      <p>{c.owner} owns the fix, due in {c.dueDays} days. Restricting accounts stops these ones. A limit stops the next ones.</p>
      <label className="row">{c.control.label}: <b>{limit}</b>
        <input className="grow" type="range" min={1} max={c.control.max} value={limit} onChange={(e) => setLimit(Number(e.target.value))} />
      </label>
      {replay && (
        <p className={replay.passes ? "done" : "warn"}>
          Replaying the recorded events: blocks {replay.attackBlocked} of {replay.attack} attacking {c.control.unit} ({replay.percent}%) and {replay.genuineBlocked} of {replay.genuine} genuine ones.{" "}
          {replay.passes ? "Passes." : "Does not pass: it needs 80% of the attack and no genuine use."}
        </p>
      )}
      <button onClick={() => send("fix", `/api/campaigns/${c.id}/fix`, { limit })}>Ship fix and close</button>
      {c.closedLimit !== null && <p className="done">Closed at a limit of {c.closedLimit}.</p>}
      {error.fix && <p className="error" role="alert">{error.fix}</p>}
    </section>
  );
}
