import { Fragment, useCallback, useEffect, useRef, useState } from "react";
import * as api from "./api";
import { AddPath, OwnPlan, PathsJson, PlannedChanges, Repair } from "./Panels";
import { Trace } from "./Trace";
import type { Change, Changes, PathSpec, Reads, Report, Want } from "./types";
import { after, count, headline, isGood, sorted, today } from "./view";

interface Work {
  plan: unknown; // null is the sample
  note: string;
  paths: PathSpec[];
  changes: Changes;
}

const SAMPLE_NOTE = "Sample change: connect the network of an acquired office to the Azure hub. Terraform found no error in it.";

export function App() {
  const [work, setWork] = useState<Work | null>(null);
  const [report, setReport] = useState<Report | null>(null);
  const [sample, setSample] = useState<{ paths: PathSpec[]; reads: Reads } | null>(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const [showRepair, setShowRepair] = useState(false);
  const [own, setOwn] = useState(false);
  const [text, setText] = useState<string | null>(null);
  const [copied, setCopied] = useState("");
  const [round, setRound] = useState(0); // a new plan or a reset also empties the forms below
  const running = useRef(false);
  const top = useRef<HTMLDivElement>(null);

  /** Shows the new state only when its check came back, so that a refused edit leaves everything as it was. */
  const run = useCallback(async (next: Work, pick?: (r: Report) => string | null): Promise<boolean> => {
    if (running.current) return false;
    running.current = true;
    setBusy(true);
    setError("");
    try {
      const r = await api.check(next.plan, next.paths, next.changes);
      setWork(next);
      setReport(r);
      setText(null);
      if (pick) setOpen(pick(r));
      return true;
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      return false;
    } finally {
      running.current = false;
      setBusy(false);
    }
  }, []);

  const firstBad = (r: Report) => sorted(r.paths).find((p) => !isGood(p))?.id ?? null;

  const reset = useCallback(async () => {
    setError("");
    try {
      const s = await api.getSample();
      setSample(s);
      setShowRepair(false);
      setOwn(false);
      setRound((n) => n + 1);
      await run({ plan: null, note: SAMPLE_NOTE, paths: s.paths, changes: {} }, firstBad);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setBusy(false);
    }
  }, [run]);

  const started = useRef(false);
  useEffect(() => {
    if (!started.current) {
      started.current = true;
      reset();
    }
  }, [reset]);

  const toggleRepair = () => {
    setShowRepair(!showRepair);
    if (!showRepair) go("repair");
  };
  const go = (id: string) => setTimeout(() => document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" }), 60);

  if (!work || !report)
    return (
      <main>
        <h1>Which network paths will this Terraform plan break?</h1>
        {error ? (
          <p className="error">
            {error} <button onClick={reset}>Try again</button>
          </p>
        ) : (
          <p role="status">Checking the sample plan…</p>
        )}
      </main>
    );

  const apply = async (changes: Changes) => {
    if (await run({ ...work, changes }, () => null)) {
      setShowRepair(false);
      top.current?.scrollIntoView({ behavior: "smooth" });
    }
  };
  const setChange = (address: string, c: Change) => run({ ...work, changes: { ...work.changes, [address]: c } });
  const clearChange = (address: string) => {
    const { [address]: _, ...rest } = work.changes;
    run({ ...work, changes: rest });
  };
  const addPaths = (more: PathSpec[]) => run({ ...work, paths: [...report.paths.map(spec), ...more] }, (r) => r.paths[r.paths.length - 1]?.id ?? null);
  const writeDown = (u: Report["unlisted"][number], want: Want) => {
    const isOpen = u.after === "open";
    addPaths(u.ports.map((port) => ({ name: `${u.from_name.split(",")[0]} to ${u.to_name.split(",")[0]}`, from: [u.from], to: u.to, port, want, new: isOpen && want === "open", impact: "", owner: "" })));
  };

  const h = headline(report);
  const { ways, counts } = report;
  const changed = new Set([...report.changes.filter((c) => !c.held).map((c) => c.address), ...report.extra.map((x) => x.address)]);
  const edits = Object.keys(work.changes).length;

  return (
    <main aria-busy={busy}>
      <header ref={top}>
        <div>
          <h1>Which network paths will this Terraform plan break?</h1>
          <p>
            For the engineer who signs off a change across Azure and AWS. It follows every connection on your list through the plan, there and back, before anything is applied.
          </p>
        </div>
        <div className="buttons">
          {ways.repair && (
            <button className="primary" disabled={busy} onClick={toggleRepair}>
              {showRepair ? "Hide the repair" : "Show the repair"}
            </button>
          )}
          <button
            disabled={busy || !sample}
            onClick={() => {
              setOwn(!own);
              if (!own) go("own");
            }}
          >
            Use your own plan
          </button>
          <button disabled={busy} onClick={reset}>
            Reset sample data
          </button>
        </div>
      </header>

      {own && sample && (
        <OwnPlan
          reads={sample.reads}
          busy={busy}
          close={() => setOwn(false)}
          use={async (plan, note) => {
            const ok = await run({ plan, note, paths: [], changes: {} }, () => null);
            if (ok) {
              setOwn(false);
              setShowRepair(false);
              setRound((n) => n + 1);
            }
            return ok;
          }}
        />
      )}
      {error && (
        <p className="error notice" role="alert">
          <span>{error}</span>
          <button onClick={() => setError("")}>Close</button>
        </p>
      )}

      <section className={`verdict ${h.tone}`} aria-live="polite">
        <p className="plan">
          {work.note} Plan: {counts.create} to add, {counts.update} to change, {counts.delete} to destroy{counts.replace ? `, ${counts.replace} to replace` : ""}.{edits > 0 && ` Checked with ${count(edits, "edit", "edits")} made here.`}
        </p>
        <h2>{h.title}</h2>
        <p className="big">{h.text}</p>
        {report.paths.some((p) => !isGood(p)) && (
          <ul className="hit">
            {sorted(report.paths)
              .filter((p) => !isGood(p))
              .slice(0, 6)
              .map((p) => (
                <li key={p.id}>
                  <b>{p.name}:</b> {after(p).toLowerCase()}. {p.impact}
                </li>
              ))}
          </ul>
        )}
        {report.findings.length > 0 && <p className="label">Found in the plan</p>}
        <ul className="findings">
          {report.findings.map((f, i) => (
            <li key={i} className={f.level}>
              {f.text}
            </li>
          ))}
        </ul>
      </section>

      {(ways.repair || ways.safe) && (
        <section className="ways">
          <h2>Three ways forward</h2>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th>Choice</th>
                  <th>Paths as they should be</th>
                  <th>What it means</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>Apply as it is</td>
                  <td className="num bad">
                    {ways.planned.good} of {ways.planned.total}
                  </td>
                  <td>{h.text}</td>
                  <td />
                </tr>
                {ways.safe && (
                  <tr>
                    <td>Apply the safe part</td>
                    <td className="num">{ways.safe.found ? `${ways.safe.good} of ${ways.safe.total}` : "none found"}</td>
                    <td>
                      {ways.safe.found
                        ? `Hold back ${ways.safe.held.length} of ${report.changes.length} changes. What is right today on your list stays right. ${ways.safe.lost.length ? `${count(ways.safe.lost.length, "path still does", "paths still do")} not work.` : ""}`
                        : "No small set of changes to hold back keeps today's paths as they are."}
                    </td>
                    <td>
                      {ways.safe.found && (
                        <button disabled={busy} onClick={() => apply(ways.safe!.changes)}>
                          Hold them back
                        </button>
                      )}
                    </td>
                  </tr>
                )}
                {ways.repair && (
                  <tr>
                    <td>Repair, then apply</td>
                    <td className={`num ${ways.repair.found ? "ok" : ""}`}>
                      {ways.repair.good} of {ways.repair.total}
                    </td>
                    <td>{ways.repair.edits.length ? `${count(ways.repair.edits.length, "edit", "edits")} to the code. ${ways.repair.found ? "Then every path on your list is as it should be." : "Not everything can be repaired here."}` : "No edit found that helps."}</td>
                    <td>
                      <button
                        className="primary"
                        disabled={busy}
                        onClick={toggleRepair}
                      >
                        {showRepair ? "Hide the repair" : "Show the repair"}
                      </button>
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>
      )}
      {showRepair && ways.repair && <Repair r={ways.repair} busy={busy} use={(c) => apply(c as Changes)} />}

      <section>
        <h2>Paths on your list</h2>
        {report.paths.length > 0 && <p className="muted">Press a path to follow its packets, hop by hop.</p>}
        <ul className="paths">
          {sorted(report.paths).map((p) => (
            <li key={p.id} className={isGood(p) ? "good" : p.verdict === "breaks" || p.verdict === "opens" ? "bad" : "look"}>
              <button className="path" aria-expanded={open === p.id} onClick={() => setOpen(open === p.id ? null : p.id)}>
                <span className="what">
                  <b>{p.name}</b>
                  <small>
                    port {p.port}, should be {p.want}
                    {p.new ? ", new" : ""}
                  </small>
                </span>
                <span className="was">
                  <small>Today</small>
                  {today(p.today)}
                </span>
                <span className="now">
                  <small>After</small>
                  <b>{after(p)}</b>
                </span>
                <span className="why">{p.after.text}</span>
              </button>
              {open === p.id && (
                <>
                  <Trace path={p} changed={changed} />
                  <button className="remove" disabled={busy} onClick={() => run({ ...work, paths: report.paths.filter((x) => x.id !== p.id).map(spec) }, () => null)}>
                    Remove this path from the list
                  </button>
                </>
              )}
            </li>
          ))}
        </ul>
        <AddPath key={`add-${round}`} places={report.places} busy={busy} add={(p) => addPaths([p])} />
        <PathsJson key={`json-${round}`} paths={report.paths.map(spec)} busy={busy} use={(paths) => run({ ...work, paths }, firstBad)} />
      </section>

      <section>
        <h2>Connections that change and are not on your list</h2>
        <p>Compared on ports 22, 443, 1433 and 3389: each pair of subnets that exists both today and after the plan, without gateway, firewall and DNS resolver subnets. Security groups of single AWS machines are not counted here. {report.scan_note}</p>
        {report.unlisted.length === 0 && <p>None.</p>}
        <ul className="unlisted">
          {report.unlisted.map((u) => (
            <li key={`${u.from}${u.to}${u.ports}`}>
              <div>
                <b>
                  {u.from_name} to {u.to_name}
                </b>
                , port {u.ports.join(", ")}: {u.today} today, <b>{u.after}</b> after.
                <br />
                <span className="muted">{u.why}</span>
              </div>
              <div className="buttons">
                <button disabled={busy} onClick={() => writeDown(u, "open")}>
                  Must be open
                </button>
                <button disabled={busy} onClick={() => writeDown(u, "closed")}>
                  Must be closed
                </button>
              </div>
            </li>
          ))}
        </ul>
      </section>

      <PlannedChanges key={`changes-${round}`} r={report} busy={busy} set={setChange} clear={clearChange} />

      <section>
        <h2>Change record</h2>
        <p>The decision, the paths, the code edits and the test for each path, ready for the change ticket.</p>
        <button
          className="primary"
          disabled={busy}
          onClick={async () => {
            setCopied("");
            setError("");
            setBusy(true);
            try {
              setText((await api.record(work.plan, report.paths.map(spec), work.changes)).text);
              go("record");
            } catch (e) {
              setError(e instanceof Error ? e.message : String(e));
            } finally {
              setBusy(false);
            }
          }}
        >
          Make the change record
        </button>
        {text !== null && (
          <Fragment>
            <textarea id="record" aria-label="Change record" readOnly rows={22} value={text} />
            <button
              onClick={async () => {
                try {
                  await navigator.clipboard.writeText(text);
                  setCopied("Copied.");
                } catch {
                  (document.getElementById("record") as HTMLTextAreaElement | null)?.select();
                  setCopied("Your browser does not allow copying. The text is selected, copy it yourself.");
                }
              }}
            >
              Copy
            </button>{" "}
            {copied}
          </Fragment>
        )}
      </section>

      <footer>
        <p>All names, addresses and networks in the sample are invented. The plan itself was made by Terraform with the Azure and AWS providers. Answers are worked out from the plan, not measured on a network.</p>
      </footer>
    </main>
  );
}

const spec = (p: PathSpec): PathSpec => ({ id: p.id, name: p.name, from: p.from, to: p.to, port: p.port, want: p.want, new: p.new, impact: p.impact, owner: p.owner });
