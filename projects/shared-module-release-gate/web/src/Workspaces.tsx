import type { Level, Result, Workspace } from "./types";

export const LABEL: Record<Level, string> = {
  lost: "Data lost", stops: "Stops half way", fails: "Plan fails", outage: "Outage", unknown: "Not judged",
  careful: "Look first", ok: "Safe",
};

export function label(w: Workspace) {
  return w.level === "ok" && w.own_change ? "Safe with own blocks" : LABEL[w.level];
}

export function Workspaces({ result, selected, select }: {
  result: Result; selected: string; select: (name: string) => void;
}) {
  return (
    <section className="panel">
      <h2>Workspaces that call the module</h2>
      <div className="scroll">
        <table>
          <thead>
            <tr><th>Workspace</th><th>Result</th><th className="n">Destroys</th><th className="wide">Next run</th><th className="wide">Version rule</th></tr>
          </thead>
          <tbody>
            {result.workspaces.map((w) => (
              <tr key={w.name} className={w.name === selected ? "on" : ""} onClick={() => select(w.name)}>
                <td>
                  <button className="link" aria-current={w.name === selected}>{w.name}</button>
                  <small>{w.team}</small>
                </td>
                <td><span className={`tag ${w.level}`}>{label(w)}</span>
                  <small className="narrow">{w.pickup === "auto" ? "Takes it" : "Stays"} <code>{w.rule || "no rule"}</code></small>
                </td>
                <td className="n">{(w.counts.delete ?? 0) + (w.counts.replace ?? 0)}</td>
                <td className="wide" title={w.pickup_why}>{w.pickup === "auto" ? <b>Takes it</b> : "Stays"}</td>
                <td className="wide"><code>{w.rule || "none"}</code></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {result.workspaces.length === 0 && <p>No workspaces yet. Add one below.</p>}
      <p className="hint">
        The lock file does not lock modules. A workspace whose rule accepts the new number takes it on its next run
        that starts with a fresh <code>terraform init</code>, as most pipelines do.
      </p>
    </section>
  );
}
