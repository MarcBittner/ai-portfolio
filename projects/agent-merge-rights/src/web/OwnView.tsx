import { useState } from "react";
import reportUrl from "../../docs/stryker-report.json?url";
import { parseGitLog } from "../core/history.ts";
import { defaultPolicy, noPart } from "../core/policy.ts";
import { type MergeRequest, partReports } from "../core/rights.ts";
import type { Measurement } from "../engine/measure.ts";
import { readReport } from "./engine.ts";
import { historyAsLog } from "./sample.ts";

const FOLDER = "tools/agent-merge-rights";
const COMMAND = `node ${FOLDER}/cli.mjs rights --repo . --stryker reports/mutation/mutation.json --since 90d`;
const LOG = "git log --first-parent -m --name-only --since=90.days";

export function OwnView({ use }: { use: (measured: Measurement, requests: MergeRequest[]) => void }) {
  const [report, setReport] = useState<{ name: string; text: string } | null>(null);
  const [log, setLog] = useState("");
  const [trouble, setTrouble] = useState("");
  const [working, setWorking] = useState(false);

  const attempt = async (action: () => Promise<void>) => {
    setWorking(true);
    setTrouble("");
    try {
      await action();
    } catch (error) {
      setTrouble(error instanceof Error ? error.message : String(error));
    } finally {
      setWorking(false);
    }
  };

  const show = () => attempt(async () => {
    const measured = await readReport(report!.text);
    if (measured.changes.length === 0) throw new Error("The report holds no change that was run.");
    const requests = parseGitLog(log);
    if (log.trim() && requests.length === 0) throw new Error("No commit with files was found in the log. Use the command shown above.");
    if (partReports(measured, defaultPolicy(), requests).length === 0) throw new Error(noPart(defaultPolicy()));
    use(measured, requests);
  });

  return (
    <>
      <section>
        <h2>On your machine</h2>
        <p>The tool is two files: <a href="/tool/cli.mjs" download>cli.mjs</a> and <a href="/tool/run-worker.mjs" download>run-worker.mjs</a>. Put both into <code>{FOLDER}/</code> of your repository. They need Node 24 and git, and send nothing anywhere.</p>
        <p>Then run Stryker with its JSON reporter, and the command. This works for TypeScript and JavaScript. Python is next: the report format is the same.</p>
        <pre>npx stryker run --reporters json{"\n"}{COMMAND}</pre>
        <p>You get the table, the rights file, the code owner rules and the CI job in the folder <code>agent-rights/</code>. Parts are the folders below <code>src</code>, <code>packages</code>, <code>apps</code>, <code>services</code> and <code>libs</code>.</p>
        <p>Stryker does not change numeric constants. It shows a missing timeout test through <code>&gt;=</code> that becomes <code>&gt;</code>. It also does not look for flaky tests.</p>
        <p>Leave out <code>--stryker</code> and the small engine of this page measures instead. It does change constants such as timeouts, and it names flaky tests. It runs Vitest tests that need no fake timers, no snapshots and no DOM.</p>
      </section>
      <section>
        <h2>In this tab</h2>
        <p>Both are read here in your browser. Nothing is sent to the server.</p>
        <label className="field">Stryker report (mutation.json)
          <input type="file" accept=".json,application/json" onChange={(event) => { const file = event.target.files?.[0]; if (file) void attempt(async () => setReport({ name: file.name, text: await file.text() })); }} />
        </label>
        {report && <p className="note">Loaded: {report.name}, {Math.round(report.text.length / 1024)} KB</p>}
        <label className="field">Merge history, from <code>{LOG}</code>
          <textarea rows={8} spellCheck={false} value={log} onChange={(event) => setLog(event.target.value)} />
        </label>
        <div className="actions">
          <button className="main" disabled={!report || working} onClick={show}>Show the rights</button>
          <button disabled={working} onClick={() => attempt(async () => {
            const response = await fetch(reportUrl);
            if (!response.ok) throw new Error("The example could not be loaded.");
            setReport({ name: "stored Stryker report of the sample", text: await response.text() });
            setLog(historyAsLog());
          })}>Fill in an example</button>
        </div>
        {trouble && <p className="trouble" role="alert">{trouble}</p>}
      </section>
    </>
  );
}
