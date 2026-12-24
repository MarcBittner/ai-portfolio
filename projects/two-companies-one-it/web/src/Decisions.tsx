import { useEffect, useState } from "react";
import type { Commit } from "./App";
import { call } from "./api";
import type { Decision, Overview, System, WaysOut, Workspace } from "./types";
import { change, fmt, newSystem, plural } from "./view";

type Props = {
  ws: Workspace; view: Overview; commit: Commit; open: (t: string | System) => void; asked: string; ask: (id: string) => void;
};

export function Decisions({ ws, view, commit, open, asked: shown, ask: setShown }: Props) {
  const now = view.decisions.filter((d) => d.urgent);
  const later = view.decisions.filter((d) => !d.urgent);
  const asked = now.find((d) => d.ways && d.system === shown);

  return (
    <section>
      <h2>To decide in the week of {fmt(ws.as_of)}</h2>
      {!now.length && <p>Nothing needs a decision this week.</p>}
      <ul className="decisions">
        {now.map((d) => (
          <li key={d.kind + d.system + d.name} className={d.kind}>
            <div className="verdict">
              <strong>{d.verdict}</strong>
              {d.due && <span>by {fmt(d.due, false)}</span>}
            </div>
            <div className="what">
              <h3>{d.title}</h3>
              <p>{d.why}</p>
            </div>
            <div className="do">
              {d.ways && (
                <button className={asked === d ? "" : "main"} aria-expanded={asked === d}
                  onClick={() => setShown(asked === d ? "" : d.system)}>
                  {asked === d ? "Hide the ways out" : "See the ways out"}
                </button>
              )}
              {(d.kind === "send" || d.kind === "unused") && (
                <button className="main" onClick={() => commit({ systems: { [d.system]: { notice: "sent" } } })}>
                  Mark notice sent
                </button>
              )}
              {d.kind === "baa" && (
                <button onClick={() => commit({ systems: { [d.system]: { baa: true } } })}>Mark BAA signed</button>
              )}
              {d.kind === "unlisted" && <AddFound ws={ws} d={d} open={open} />}
            </div>
            {asked === d && (
              <Ways ws={ws} system={d.system} use={async (p) => { if (await commit(p)) setShown(""); }} />
            )}
          </li>
        ))}
      </ul>
      {later.length > 0 && (
        <details>
          <summary>{plural(later.length, "letter or contract", "letters and contracts")} for later</summary>
          <ul className="later">
            {later.map((d) => (
              <li key={d.kind + d.system}>
                <span>{d.due ? fmt(d.due) : ""}</span>
                <button className="link" onClick={() => open(d.system)}>{d.title}</button>
                <p>{d.why}</p>
              </li>
            ))}
          </ul>
        </details>
      )}
    </section>
  );
}

function AddFound({ ws, d, open }: { ws: Workspace; d: Decision; open: Props["open"] }) {
  const found = ws.sign_ins?.unlisted.find((u) => u.name === d.name);
  return (
    <button onClick={() => open(newSystem(ws, d.name.slice(0, 60), found?.people, Object.keys(found?.clinics ?? {}).length))}>
      Add it to the list
    </button>
  );
}

function Ways({ ws, system, use }: { ws: Workspace; system: string; use: (p: WaysOut["ways"][0]["patch"]) => void }) {
  const [out, setOut] = useState<WaysOut | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    let current = true;
    setOut(null);
    setError("");
    call<WaysOut>("/api/ways-out", { workspace: ws, system })
      .then((o) => current && setOut(o), (e) => current && setError(e.message));
    return () => { current = false; };
  }, [ws, system]);

  if (error) return <p className="error">{error}</p>;
  if (!out) return <p>Working out the whole plan again for each way…</p>;
  return (
    <div className="ways">
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Way out</th><th>Off on</th><th>To spare</th><th className="num">Cost change</th>
              <th className="num">Site-days without a tool</th><th />
            </tr>
          </thead>
          <tbody>
            {out.ways.map((w) => (
              <tr key={w.key} className={w.best ? "best" : ""}>
                <td className="wide">
                  <strong>{w.title}</strong>
                  {w.best && <em>Advised</em>}
                  <p>{w.detail}</p>
                  {w.side_effects.map((e) => <p className="effect" key={e}>{e}</p>)}
                </td>
                <td className="keep" data-label="Off on">{fmt(w.off, false)}</td>
                <td className="keep" data-label="To spare">{w.key === "renew" ? "renewed" : w.slack_days === null ? "none" : plural(w.slack_days, "day")}</td>
                <td className="num" data-label="Cost change">{change(w.money_change)}</td>
                <td className={`num ${w.clinic_days ? "bad" : ""}`} data-label="Site-days without a tool">{w.clinic_days}</td>
                <td>
                  {Object.keys(w.patch).length > 0
                    ? <button className={w.best ? "main" : ""} onClick={() => use(w.patch)}>Use this</button>
                    : "As planned"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="small">
        Cost change is against the plan as it stands. The advice goes to the fewest site-days, then the lowest cost. One
        site without a tool for one day is one site-day.
      </p>
      {out.unavailable.map((u) => <p className="small" key={u.title}><strong>Not possible: {u.title}.</strong> {u.reason}</p>)}
    </div>
  );
}
