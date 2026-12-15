import { useCallback, useEffect, useMemo, useState } from "react";
import * as api from "./api";
import { Canvas } from "./Canvas";
import { describeChange, proposalFor, requiredReviewer, selectGhost } from "./model";
import type { Recheck, State } from "./types";
import { findingNets } from "./wires";

type Tab = "findings" | "proposal" | "review";

export function App() {
  const [state, setState] = useState<State | null>(null);
  const [tab, setTab] = useState<Tab>("findings");
  const [selected, setSelected] = useState<string | null>(null);
  const [hover, setHover] = useState<string[]>([]);
  const [rechecks, setRechecks] = useState<Record<string, Recheck>>({});
  const [reviewer, setReviewer] = useState("");
  const [useModel, setUseModel] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [csv, setCsv] = useState<string | null>(null);
  const [note, setNote] = useState<string | null>(null);

  useEffect(() => {
    api.getState().then(setState, (e: Error) => setError(e.message));
  }, []);

  const run = useCallback(async <T,>(fn: () => Promise<T>): Promise<T | null> => {
    setBusy(true);
    setError(null);
    try {
      return await fn();
    } catch (e) {
      setError((e as Error).message);
      return null;
    } finally {
      setBusy(false);
    }
  }, []);

  const finding = state?.findings.find((f) => f.id === selected) ?? null;
  const proposal = state ? proposalFor(state.proposals, selected) : null;
  const ghost = selectGhost(proposal);
  const highlight = useMemo(() => {
    if (hover.length) return hover;
    return state && finding ? findingNets(state.design, finding) : [];
  }, [hover, state, finding]);

  if (!state) {
    return (
      <main className="app">
        <p role="status">{error ?? "Loading the synthetic board..."}</p>
      </main>
    );
  }

  const required = proposal ? requiredReviewer(state.rules, proposal.rule) : null;
  const check = proposal ? rechecks[proposal.id] : undefined;

  const doReset = async () => {
    const s = await run(api.reset);
    if (s) {
      setState(s);
      setSelected(null);
      setRechecks({});
      setReviewer("");
      setCsv(null);
      setNote(null);
      setTab("findings");
    }
  };

  const doPropose = async () => {
    if (!finding) return;
    const p = await run(() => api.propose(finding.id, useModel));
    if (!p) return;
    const s = await run(api.getState);
    if (s) setState(s);
    setReviewer("");
    setTab("proposal");
  };

  const doRecheck = async () => {
    if (!proposal) return;
    const r = await run(() => api.recheck(proposal.id));
    if (r) setRechecks((m) => ({ ...m, [proposal.id]: r }));
  };

  const doDecide = async (decision: "approve" | "reject") => {
    if (!proposal) return;
    const s = await run(() => api.decide(proposal.id, decision, reviewer));
    if (s) {
      setState(s);
      setNote(
        decision === "approve"
          ? `Approved. Checkpoint ${s.checkpoints[s.checkpoints.length - 1].id} created; ${s.findings.length} findings open.`
          : "Rejected. The ghost edit is gone and the design is unchanged.",
      );
      setReviewer("");
    }
  };

  const autofix = async () => {
    setBusy(true);
    setError(null);
    try {
      let s = state;
      for (const f of s.findings) {
        const p = await api.propose(f.id, false);
        if (!p.change) continue;
        const who = requiredReviewer(s.rules, f.rule);
        if (!who) continue;
        s = await api.decide(p.id, "approve", who.name);
      }
      setState(s);
      setSelected(null);
      setNote(`Cleared with rules-engine proposals, each signed by its required reviewer. ${s.findings.length} findings open.`);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const doExport = async () => {
    const text = await run(api.exportBom);
    if (text !== null) setCsv(text);
  };

  return (
    <main className="app">
      <header className="top">
        <div>
          <h1>Verified copilot on a schematic canvas</h1>
          <p className="sub">
            Synthetic sensor board. The copilot proposes, the rules re-check, an engineer approves into a checkpoint.
          </p>
        </div>
        <button type="button" id="reset" onClick={doReset} disabled={busy}>
          Reset the board
        </button>
      </header>

      <section className="guide" data-t="guide">
        <div>
          <h2>Try this (about 3 minutes)</h2>
          <ol>
            <li>Hover a finding in the list: its net lights up on the canvas.</li>
            <li>Pick &ldquo;U3 has no decoupling capacitor&rdquo; and press Propose a fix. A dashed ghost capacitor appears.</li>
            <li>Press Re-check: the Decoupling rule flips to pass and the other four rules are unchanged.</li>
            <li>Send to review, sign as the required reviewer and Approve: checkpoint v2 lists the added part.</li>
            <li>Clear the other findings, then export the BOM.</li>
          </ol>
        </div>
        <div>
          <h2>Where AI is used</h2>
          <p>
            Nowhere on this guided path. Proposals come from a <strong>Rules engine (no model)</strong>, and tested code
            computes every finding and decides every pass or fail.
            {state.model_available
              ? " A model can be asked for the proposal instead; the rules re-check it and throw it away if it fails."
              : " A model gateway can be connected to propose instead; its answer would still be re-checked by the rules."}{" "}
            A named reviewer approves.
          </p>
          <p>All parts, values and people here are synthetic.</p>
        </div>
      </section>

      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {note && (
        <p className="note" role="status" data-t="note">
          {note}
        </p>
      )}

      <div className="split">
        <Canvas
          design={state.design}
          layout={state.layout}
          findings={state.findings}
          ghost={ghost}
          selected={selected}
          highlight={highlight}
          onSelect={(id) => {
            setSelected(id);
            setTab("findings");
          }}
          onHover={setHover}
        />

        <aside className="panel">
          <nav className="tabs" role="tablist">
            {(
              [
                ["findings", `1 Findings (${state.findings.length})`],
                ["proposal", "2 Propose and verify"],
                ["review", "3 Review and release"],
              ] as [Tab, string][]
            ).map(([id, label]) => (
              <button
                key={id}
                type="button"
                role="tab"
                aria-selected={tab === id}
                className={tab === id ? "on" : ""}
                data-tab={id}
                onClick={() => setTab(id)}
              >
                {label}
              </button>
            ))}
          </nav>

          {tab === "findings" && (
            <div data-t="findings">
              {state.findings.length === 0 && <p>No open findings. The BOM gate is open.</p>}
              <ul className="findings">
                {state.findings.map((f, i) => (
                  <li key={f.id}>
                    <button
                      type="button"
                      data-finding={f.id}
                      className={f.id === selected ? "finding sel" : "finding"}
                      onClick={() => setSelected(f.id)}
                      onPointerEnter={() => setHover(findingNets(state.design, f))}
                      onPointerLeave={() => setHover([])}
                    >
                      <span className="badge">{i + 1}</span>
                      <span>
                        <strong>{f.title}</strong>
                        <small>{f.rule}</small>
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
              {finding && (
                <div className="card" data-t="finding-detail">
                  <p>{finding.detail}</p>
                  {state.model_available && (
                    <label className="check">
                      <input type="checkbox" checked={useModel} onChange={(e) => setUseModel(e.target.checked)} /> Ask a
                      model for the proposal (the rules still re-check it)
                    </label>
                  )}
                  <button type="button" id="propose" className="primary" onClick={doPropose} disabled={busy}>
                    {proposal && proposal.status === "pending" ? "View proposed fix" : "Propose a fix"}
                  </button>
                </div>
              )}
            </div>
          )}

          {tab === "proposal" && (
            <div data-t="proposal">
              {!proposal && <p>Select a finding and press Propose a fix.</p>}
              {proposal && (
                <div className="card">
                  <h3>Proposed fix</h3>
                  <p className="who">{proposal.label}</p>
                  <p>
                    <strong>{describeChange(proposal.change)}</strong>
                  </p>
                  {proposal.reason && <p>{proposal.reason}</p>}
                  {proposal.note && <p className="warn">{proposal.note}</p>}
                  <p className="muted">
                    {proposal.status === "pending"
                      ? "Shown as a dashed ghost edit on the canvas. Nothing changes until it is approved."
                      : `Status: ${proposal.status}.`}
                  </p>
                  {proposal.status === "pending" && proposal.change && (
                    <button type="button" id="recheck" className="primary" onClick={doRecheck} disabled={busy}>
                      Re-check
                    </button>
                  )}
                  {check && (
                    <div data-t="recheck">
                      <table className="rules">
                        <thead>
                          <tr>
                            <th>Rule</th>
                            <th>Open before</th>
                            <th>Open after</th>
                            <th>Result</th>
                          </tr>
                        </thead>
                        <tbody>
                          {check.rules.map((r) => (
                            <tr key={r.rule} data-rule={r.rule} className={r.status}>
                              <td>{r.title}</td>
                              <td>{r.before}</td>
                              <td>{r.after}</td>
                              <td>{r.status === "pass" ? "Pass" : "Fail"}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                      <p className={check.passed ? "ok" : "warn"}>
                        {check.passed
                          ? "The finding clears and nothing new appears."
                          : "This change does not clear the finding or it creates a new one."}
                      </p>
                      {check.passed && proposal.status === "pending" && (
                        <button type="button" id="to-review" className="primary" onClick={() => setTab("review")}>
                          Send to review
                        </button>
                      )}
                    </div>
                  )}
                </div>
              )}
            </div>
          )}

          {tab === "review" && (
            <div data-t="review">
              <h3>Awaiting review</h3>
              {proposal && proposal.status === "pending" && required ? (
                <div className="card">
                  <p>
                    {describeChange(proposal.change)} Required reviewer: <strong>{required.name}</strong> ({required.role}).
                  </p>
                  <label>
                    Reviewer{" "}
                    <select id="reviewer" value={reviewer} onChange={(e) => setReviewer(e.target.value)}>
                      <option value="">Choose a reviewer</option>
                      {state.reviewers.map((r) => (
                        <option key={r.name} value={r.name}>
                          {r.name} ({r.role})
                        </option>
                      ))}
                    </select>
                  </label>
                  <button type="button" id="reviewer-required" onClick={() => setReviewer(required.name)}>
                    Sign as {required.name}
                  </button>
                  {reviewer && <p className="who" data-t="signed">Signing as {reviewer}</p>}
                  <div className="row">
                    <button type="button" id="approve" className="primary" disabled={busy || !reviewer} onClick={() => doDecide("approve")}>
                      Approve
                    </button>
                    <button type="button" id="reject" disabled={busy || !reviewer} onClick={() => doDecide("reject")}>
                      Reject
                    </button>
                  </div>
                </div>
              ) : (
                <p className="muted">Nothing waiting. Propose a fix for a finding first.</p>
              )}

              <h3>Checkpoints</h3>
              <ol className="checkpoints">
                {[...state.checkpoints].reverse().map((c) => (
                  <li key={c.id} data-checkpoint={c.id}>
                    <strong>{c.id}</strong> {c.name}
                    <small>
                      {c.reviewer ? ` reviewed by ${c.reviewer}` : " starting point"} at {c.at}, {c.findings_open} findings open
                    </small>
                    {c.diff.length > 0 && (
                      <ul className="diff">
                        {c.diff.map((d, i) => (
                          <li key={i} className={d.kind}>
                            {d.kind} {d.ref}: {d.detail}
                          </li>
                        ))}
                      </ul>
                    )}
                  </li>
                ))}
              </ol>

              <h3>Bill of materials</h3>
              <p data-bom-gate={state.bom.gate} className={state.bom.gate === "open" ? "ok" : "warn"}>
                {state.bom.gate === "open"
                  ? "Export is open: no findings remain."
                  : `Export is blocked: ${state.bom.open_findings} findings are still open.`}
              </p>
              <div className="row">
                <button type="button" id="export-bom" className="primary" disabled={busy || state.bom.gate === "blocked"} onClick={doExport}>
                  Export BOM
                </button>
                {state.bom.gate === "blocked" && (
                  <button type="button" id="autofix-all" disabled={busy} onClick={autofix}>
                    Clear the remaining {state.bom.open_findings} (rules engine, each signed by its reviewer)
                  </button>
                )}
              </div>
              {csv !== null && (
                <pre data-t="csv" className="csv">
                  {csv}
                </pre>
              )}
              <table className="bom">
                <thead>
                  <tr>
                    <th>Ref</th>
                    <th>Value</th>
                    <th>Footprint</th>
                  </tr>
                </thead>
                <tbody>
                  {state.bom.rows.map((r) => (
                    <tr key={r.ref}>
                      <td>{r.ref}</td>
                      <td>{r.value}</td>
                      <td>{r.footprint}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </aside>
      </div>

      <footer>
        <p>Independent portfolio demo built for Artifact; not affiliated with Artifact and not their product.</p>
        <p>
          Not claimed: multi-user real-time collaboration, physics simulation beyond the rule checks, ECAD library depth.
        </p>
      </footer>
    </main>
  );
}
