import type { Target } from "./types";
import { mayKeep } from "./view";

const KIND: Record<string, string> = {
  file: "read", folder: "listed", absent: "looked for, not there", variable: "variable read", outside: "outside the workspace",
};

export default function Detail({ t }: { t: Target }) {
  const keep = mayKeep(t);
  return (
    <>
      <h2>{t.name} <span className={"tag " + keep.tone}>{keep.text}</span></h2>
      <p className="why">{t.why}</p>
      <dl className="keys">
        <dt>Key on main</dt><dd><code>{t.main_key || "not on main"}</code></dd>
        <dt>Key the cache was asked for</dt><dd><code>{t.asked_key}</code> {t.main_key && (t.cached ? "same, so the old result is served" : t.main_key === t.asked_key ? "same, but nothing was stored, so it runs" : "different, so it runs")}</dd>
        {t.real_key !== t.asked_key && <><dt>Key with the real inputs</dt><dd><code>{t.real_key}</code> because a target before it gave something else</dd></>}
      </dl>
      {t.diff.map((d) => (
        <figure key={d.path}>
          <figcaption>{d.path === "result" ? "Result" : d.path}: <span className="minus">- {t.compared === "two runs" ? "first run" : "from the cache"}</span>, <span className="plus">+ {t.compared === "two runs" ? "another run" : "real run"}</span></figcaption>
          <pre>{d.lines.map((l, i) => <span key={i} className={l[0] === "-" ? "minus" : l[0] === "+" ? "plus" : ""}>{l + "\n"}</span>)}</pre>
        </figure>
      ))}
      <h3>What it used</h3>
      <div className="scroll">
        <table>
          <thead><tr><th>Name</th><th>How</th><th>In BUILD?</th><th>Against main</th></tr></thead>
          <tbody>
            {t.reads.map((r) => (
              <tr key={r.kind + r.name} className={r.declared ? "" : "missing"}>
                <td><code>{r.name === "*" ? "all variable names" : r.name}</code></td>
                <td>{KIND[r.kind]}</td>
                <td>{r.declared ? `yes, ${r.declared}` : "no"}</td>
                <td>{r.declared === "deps" ? "built" : r.changed ? "changed" : "same"}</td>
              </tr>
            ))}
            {!t.reads.length && <tr><td colSpan={4}>Nothing but its own script.</td></tr>}
          </tbody>
        </table>
      </div>
      {t.unread.length > 0 && (
        <p className="small">In BUILD but not used in these two runs: {t.unread.map((u) => <code key={u}>{u}</code>)}. Each change to it costs a rebuild. Other data may still need it, so check the script before removing it.</p>
      )}
      {t.real.log && <><h3>What it printed</h3><pre>{t.real.log}</pre></>}
    </>
  );
}
