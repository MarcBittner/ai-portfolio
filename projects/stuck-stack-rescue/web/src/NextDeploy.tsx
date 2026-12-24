import { useState } from "react";
import call from "./api";
import type { After, Draft, Gate, Templates } from "./types";
import { gateHeadline, name, typeName } from "./view";

interface Props { events: string; templates: Templates; rounds: Draft[]; after: After }

const RUNS: Record<string, string> = {
  old: "Old release", new: "New release", gone: "Deleted", removed: "Removed again", unclear: "Not known",
};

export default function NextDeploy({ events, templates, rounds, after }: Props) {
  const stacks = after.patches.filter((p) => templates[p.stack]?.before).map((p) => p.stack);
  const original = Object.fromEntries(stacks.map((s) => [s, templates[s].before]));
  const [texts, setTexts] = useState<Record<string, string>>(original);
  const [gate, setGate] = useState<Gate | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function check(candidates: Record<string, string>) {
    setBusy(true); setError("");
    try {
      setGate(await call<Gate>("/api/next-deploy", { events, templates, rounds, candidates }));
    } catch (e) {
      setGate(null); setError((e as Error).message);
    } finally { setBusy(false); }
  }
  const correct = () => {
    const next = { ...texts };
    for (const p of after.patches) if (p.text) next[p.stack] = p.text;
    setTexts(next);
    void check(next);
  };
  const hasTemplates = Object.values(templates).some((t) => t.before && t.attempted);
  const fixable = after.patches.some((p) => p.text);

  return (
    <>
      <section className="panel">
        <h2>What production would run</h2>
        <div className="scroll"><table>
          <thead><tr><th>Resource</th><th>Runs</th><th>Setting: old → new</th></tr></thead>
          <tbody>{after.runs.map((r) => (
            <tr key={r.token} className={`runs-${r.runs}`}>
              <td data-label="Resource"><strong>{r.logical}</strong><br /><small>{typeName(r.type)}</small></td>
              <td data-label="Runs"><span className="tag">{RUNS[r.runs]}</span></td>
              <td data-label="Setting: old → new">{r.changes.map((c) => <div key={c.setting}><code>{c.setting}: {c.old} → {c.new}</code></div>)}
                {r.changes.length === 0 && <small>{hasTemplates ? "No setting of its own changed" : "Needs both templates"}</small>}</td>
            </tr>))}</tbody>
        </table></div>
        {after.risks.length > 0 && <>
          <h3>Check before you call it over</h3>
          <ul>{after.risks.map((r) => <li key={r}>{r}</li>)}</ul>
        </>}
      </section>

      {after.out_of_line.length === 0
        ? <section className="panel good"><h2>The next deploy can go</h2>
          <p>Nothing was skipped, so the template still matches what runs. Correct the change that failed first and deploy.</p>
        </section>
        : <section className="panel">
          <h2>Can the next deploy go out?</h2>
          <p>The stack would be unlocked, but the old template is wrong
            about {after.out_of_line.map((o) => name(o.token).logical).join(" and ")}. If it goes out unchanged, the
            stack can get stuck again.</p>
          <div className="row">
            <button disabled={busy || !stacks.length} onClick={() => check(texts)}>Check next deploy</button>
            {fixable && <button className="quiet" disabled={busy} onClick={correct}>Apply the correction</button>}
          </div>
          {error && <p role="alert">{error}</p>}
          {gate && <div className={`verdict ${gateHeadline(gate).tone}`} role="status">
            <strong>{gateHeadline(gate).text}</strong>
            {gate.problems.length > 0 && <div className="scroll"><table>
              <thead><tr><th>Resource</th><th>Setting</th><th>Template says</th><th>Runs</th><th>Why it matters</th></tr></thead>
              <tbody>{gate.problems.map((p) => (
                <tr key={p.token + p.setting + p.template}><td data-label="Resource">{name(p.token).logical}</td><td data-label="Setting"><code>{p.setting}</code></td>
                  <td data-label="Template says"><code>{p.template}</code></td>
                  <td data-label="Runs"><code>{p.running || "-"}</code></td><td data-label="Why it matters">{p.why}</td></tr>))}</tbody>
            </table></div>}
            {gate.notes.map((n) => <p key={n}>{n}</p>)}
          </div>}
          {after.patches.map((p) => (
            <div key={p.stack}>
              <h3>{p.stack}</h3>
              {p.note && <p>{p.note}</p>}
              {p.diff && <pre className="diff">{p.diff.split("\n").map((l, i) => (
                <span key={i} className={/^\+(?!\+\+ )/.test(l) ? "add" : /^-(?!-- )/.test(l) ? "del" : ""}>{l + "\n"}</span>))}</pre>}
              {stacks.includes(p.stack) && <details>
                <summary>Edit the next template of this stack</summary>
                <textarea aria-label={`Next template of ${p.stack}`} rows={14} spellCheck={false} value={texts[p.stack]}
                  onChange={(e) => { setTexts({ ...texts, [p.stack]: e.target.value }); setGate(null); }} />
              </details>}
            </div>))}
        </section>}
    </>
  );
}
