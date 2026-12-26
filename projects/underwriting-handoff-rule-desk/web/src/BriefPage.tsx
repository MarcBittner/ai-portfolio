import { useMemo, useState } from "react";
import { makeBrief, toMarkdown } from "./brief";
import type { State } from "./state";

export function BriefPage({ state }: { state: State }) {
  const brief = useMemo(() => makeBrief({ rule: state.shared, exception: state.exception, limits: state.limits, guardrails: state.guardrails }), [state]);
  const [said, setSaid] = useState("");
  const text = toMarkdown(brief);
  const copy = () =>
    Promise.resolve()
      .then(() => navigator.clipboard.writeText(text))
      .then(() => setSaid("Copied."), () => setSaid("The browser did not allow copying. Use the download."));
  const download = () => {
    const url = URL.createObjectURL(new Blob([text], { type: "text/markdown" }));
    Object.assign(document.createElement("a"), { href: url, download: "handoff-rule-brief.md" }).click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    setSaid("Saved as handoff-rule-brief.md.");
  };
  return (
    <main className="brief">
      <h1>Pod brief</h1>
      <p className="lede">What engineers need to build your rule: the why, the numbers, what is not proven, and one acceptance case per file. It follows your settings.</p>
      <p className="row">
        <button className="main" onClick={copy}>Copy as Markdown</button>
        <button onClick={download}>Download</button>
        <span role="status">{said}</span>
      </p>
      <article>
        <h2>{brief.title}</h2>
        <p className={`stamp ${brief.ready ? "ok" : "no"}`}>{brief.decision}</p>
        {brief.sections.map((s) => (
          <section key={s.title}>
            <h3>{s.title}</h3>
            {s.table && (
              <div className="scroll">
                <table>
                  <thead><tr>{s.table[0].map((c) => <th key={c} scope="col">{c}</th>)}</tr></thead>
                  <tbody>{s.table.slice(1).map((r) => <tr key={r[0]}>{r.map((c, i) => <td key={i}>{c}</td>)}</tr>)}</tbody>
                </table>
              </div>
            )}
            {s.text?.map((t) => <p key={t}>{t}</p>)}
            {s.bullets && s.bullets.length > 0 && <ul>{s.bullets.map((b) => <li key={b}>{b}</li>)}</ul>}
          </section>
        ))}
      </article>
    </main>
  );
}
