import { useState } from "react";
import type { Report } from "./types";
import { runbookText, when } from "./view";

export function Plan({ report }: { report: Report }) {
  return (
    <section className="after">
      {report.rollback && (
        <div>
          <h2>If it goes wrong</h2>
          <Way name="Put back the workflow definitions only" way={report.rollback.workflow} />
          <Way name="Revert the whole release" way={report.rollback.everything} />
          {report.rollback.unjudged.map((text) => <p key={text}>Not judged: {text}</p>)}
        </div>
      )}
      {report.runbook.length > 0 && (
        <div>
          <h2>Runbook</h2>
          <ol>{report.runbook.map((step) => <li key={step}>{step}</li>)}</ol>
          <button onClick={() => save(runbookText(report))}>Download runbook</button>
        </div>
      )}
      {report.edits.length > 0 && (
        <div>
          <h2>Changes to merge</h2>
          {report.edits.map((edit) => (
            <details key={edit.finding}>
              <summary>{edit.title}</summary>
              <pre>{edit.code}</pre>
              {edit.until && <p>Needed until {when(edit.until)}.</p>}
            </details>
          ))}
        </div>
      )}
      <div>
        <h2>Status note</h2>
        <pre className="note">{report.note}</pre>
        <Copy text={report.note} />
      </div>
    </section>
  );
}

function Way({ name, way }: { name: string; way: { clean: boolean; problems: string[] } }) {
  return (
    <div className={`way ${way.clean ? "clean" : "dirty"}`}>
      <strong>{name}: {way.clean ? "safe" : way.problems.length ? "breaks runs" : "check by hand"}</strong>
      {way.problems.length > 0 && <ul className="plain">{way.problems.map((p) => <li key={p}>{p}</li>)}</ul>}
    </div>
  );
}

function Copy({ text }: { text: string }) {
  const [said, setSaid] = useState("Copy note");
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setSaid("Copied");
    } catch {
      setSaid("Select the text and copy it by hand");
    }
    setTimeout(() => setSaid("Copy note"), 2000);
  };
  return <button onClick={copy}>{said}</button>;
}

function save(text: string) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([text], { type: "text/markdown" }));
  link.download = "runbook.md";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
