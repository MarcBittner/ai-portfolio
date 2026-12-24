import { useEffect, useMemo, useReducer, useState } from "react";
import { makeId, SeatLink, type Socket } from "./link";
import { Pane, SEATS } from "./Pane";
import type { Proposal, RoomState, Row, SeatName } from "./types";

function roomKey(): string {
  const found = /^#([a-z0-9]{8,24})$/.exec(location.hash)?.[1];
  if (found) return found;
  const key = makeId(14);
  history.replaceState(null, "", `#${key}`);
  return key;
}

const UNIT: Record<string, [string, string, number]> = {
  low_voltage: ["voltage", "V", 2], too_hot: ["wire temperature", "°C", 0], fuse_load: ["fuse current", "A", 1],
};

const count = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;

function Reading({ row, at }: { row: Row; at: "mine" | "theirs" | "merged" }) {
  const unit = UNIT[row.rule];
  if (at === "merged" && !unit) return <td className="fail">{row.text}</td>;
  if (row[at] === null || !unit) return <td className={at === "merged" ? "fail" : ""}>{unit ? "no reading" : "passes"}</td>;
  return <td className={at === "merged" ? "fail" : ""}>{row[at]!.toFixed(unit[2])} {unit[1]}</td>;
}

export function App() {
  const [, redraw] = useReducer((n: number) => n + 1, 0);
  const room = useMemo(roomKey, []);
  const [links] = useState(() => {
    const make = (seat: SeatName) => {
      const client = makeId(12);
      const url = `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws/${room}?client=${client}&seat=${seat}`;
      return new SeatLink(seat, client, () => new WebSocket(url) as unknown as Socket, redraw);
    };
    return { harness: make("harness"), payload: make("payload") };
  });
  const [selected, setSelected] = useState<Record<SeatName, string | null>>({ harness: "W3", payload: "LID" });
  const [step, setStep] = useState(0);
  const [leave, setLeave] = useState("");
  const [proposal, setProposal] = useState<Proposal | null>(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    links.harness.connect();
    links.payload.connect();
    const reload = () => location.reload();
    addEventListener("hashchange", reload);
    return () => {
      removeEventListener("hashchange", reload);
      links.harness.goOffline();
      links.payload.goOffline();
    };
  }, [links]);
  useEffect(() => { links.harness.select(selected.harness); }, [links, selected.harness, links.harness.status]);
  useEffect(() => { links.payload.select(selected.payload); }, [links, selected.payload, links.payload.status]);

  const live = [links.harness, links.payload].filter((l) => l.status === "live");
  const best = (live.length ? live : [links.harness, links.payload]).reduce((a, b) => ((b.state?.rev ?? 0) > (a.state?.rev ?? 0) ? b : a));
  const state: RoomState | null = best.state;
  if (!links.harness.state || !links.payload.state || !state)
    return <main><p role="status">{links.harness.notice || "Opening the drawing."}</p></main>;

  const post = async <T,>(action: string, body: object = {}): Promise<T | null> => {
    setBusy(true);
    setMessage("");
    try {
      const r = await fetch(`/api/rooms/${room}/${action}`, {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ rev: state.rev, epoch: state.epoch, seat: best.seat, client: best.client, ...body }),
      });
      const data = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : `The server answered ${r.status}`);
      return data as T;
    } catch (e) {
      setMessage(e instanceof TypeError ? "The server cannot be reached. Try again." : (e as Error).message);
      return null;
    } finally {
      setBusy(false);
    }
  };

  const pick = (seat: SeatName, key: string | null) => setSelected((s) => ({ ...s, [seat]: key }));
  const findFix = async () => {
    const found = await post<Proposal>("fix", { leave });
    setProposal(found);
    if (found) setStep((s) => (s === 3 ? 4 : s));
  };
  const applyFix = async (id: string) => {
    if (await post("apply", { option: id })) {
      setProposal(null);
      setStep((s) => (s === 4 ? 5 : s));
    }
  };
  const reset = async () => {
    if (!(await post("reset"))) return;
    for (const l of [links.harness, links.payload]) { l.forget(); if (l.status !== "live") l.connect(); }
    setProposal(null);
    setLeave("");
    setStep(0);
    setSelected({ harness: "W3", payload: "LID" });
  };

  const guide = [
    { text: "Harness goes offline and thins W3 to 18 AWG", run: () => {
      links.harness.goOffline();
      pick("harness", "W3");
      links.harness.edit({ kind: "set", target: "wire", key: "W3", field: "awg", value: 18 });
      setStep(1);
    } },
    { text: "Payload raises LIDAR to 110 W", run: () => {
      pick("payload", "LID");
      links.payload.edit({ kind: "set", target: "node", key: "LID", field: "power", value: 110 });
      setStep(2);
    } },
    { text: "Harness reconnects", run: () => { links.harness.connect(); setStep(3); } },
    { text: "Find a fix", run: findFix },
    { text: "Apply the first fix", run: () => { if (proposal?.options[0]) void applyFix(proposal.options[0].id); } },
  ];

  const { report, solved, held, released } = state;
  const failing = new Set(solved.findings.map((f) => f.key));
  const fresh = proposal?.rev === state.rev ? proposal : null;
  const open = report?.rows.some((r) => failing.has(r.key));

  return (
    <main>
      <header className="top">
        <div>
          <h1>Harness diagram merge check</h1>
          <p>Two engineers edit one 24 V rover harness. Each edit can be safe alone and still brown out a load once both land.
            Every merge is solved again here before anyone cuts wire.</p>
        </div>
        <button onClick={reset} disabled={busy}>Reset sample data</button>
      </header>

      <ol className="guide" aria-label="Guided path">
        {guide.map((g, i) => (
          <li key={g.text} className={i < step ? "done" : i === step ? "now" : ""}>
            <button onClick={g.run} disabled={i !== step || busy}>{i + 1}. {g.text}</button>
          </li>
        ))}
      </ol>

      <section className={`verdict ${solved.findings.length ? "fail" : "pass"}`} aria-label="Drawing status">
        <div aria-live="polite">
          <strong>Revision {state.rev}: {solved.findings.length ? count(solved.findings.length, "rule") + " broken" : "every rule passes"}</strong>
          <span>{solved.grams.toFixed(0)} g of copper</span>
          {held.length > 0 && <span>{count(held.length, "edit")} held</span>}
          {released && <span>Revision {released.rev} released by {released.seat}. <a href={`/api/rooms/${room}/wire-list.csv`}>Download wire list</a></span>}
        </div>
        <button onClick={() => post("release")} disabled={busy}>Release to build</button>
        {solved.findings.length > 0 && <ul>{solved.findings.map((f) => <li key={f.key}>{f.text}</li>)}</ul>}
        {message && <p className="notice" role="alert">{message}</p>}
      </section>

      {report && (
        <section className="card" aria-label="Merge result">
          <h2>{report.status === "clash" ? (open ? "Both edits merged. Together they fail." : "The clash from this merge is cleared.")
            : report.held ? "Merged. One value was changed on both sides, so it is held." : "Merged. Nothing new fails."}</h2>
          <p><b className={report.seat}>{SEATS[report.seat]}</b>, from revision {report.base}: {report.mine.join("; ") || "nothing applied"}.{" "}
            <b className={report.other}>{SEATS[report.other]}</b>, meanwhile: {report.theirs.join("; ")}.</p>
          {report.rows.length > 0 && (
            <div className="scroll"><table>
              <thead><tr><th>Check</th><th>Limit</th><th>{SEATS[report.seat]} alone</th>
                <th>{SEATS[report.other]} alone</th><th>Merged, revision {report.rev}</th><th>Now</th></tr></thead>
              <tbody>{report.rows.map((r) => (
                <tr key={r.key}>
                  <th>{r.label} {UNIT[r.rule]?.[0] ?? "supply"}</th>
                  <td>{r.limit === null ? "must work" : `${r.limit} ${UNIT[r.rule]?.[1] ?? "A"}`}</td>
                  <Reading row={r} at="mine" /><Reading row={r} at="theirs" /><Reading row={r} at="merged" />
                  <td>{failing.has(r.key) ? "still fails" : "passes"}</td>
                </tr>))}</tbody>
            </table></div>
          )}
        </section>
      )}

      {held.length > 0 && (
        <section className="card" aria-label="Held edits">
          <h2>Changed on both sides: choose one</h2>
          {held.map((h) => (
            <div className="held" key={h.id}>
              <span><b>{h.label}</b>: the drawing has <b>{h.current_text}</b> ({h.other}), {h.seat} wants <b>{h.mine_text}</b></span>
              <button disabled={best.status !== "live"} onClick={() => best.resolve(h.id, "theirs", h.current)}>Keep the drawing</button>
              <button disabled={best.status !== "live"} onClick={() => best.resolve(h.id, "mine", h.current)}>
                {h.kind === "delete" ? "Delete the wire" : h.kind === "gone" ? `Restore the wire with ${h.mine_text}` : `Use ${h.mine_text}`}</button>
            </div>
          ))}
        </section>
      )}

      {solved.findings.length > 0 && (
        <section className="card" aria-label="Fix finder">
          <h2>Fix it without changing a load</h2>
          <form onSubmit={(e) => { e.preventDefault(); void findFix(); }}>
            <label>Wires to leave alone <input value={leave} maxLength={80} placeholder="for example W3" onChange={(e) => setLeave(e.target.value)} /></label>
            <button disabled={busy}>{busy ? "Working" : "Find a fix"}</button>
          </form>
          {fresh && <>
            <p>{fresh.note} {fresh.tested} changes solved, {fresh.options.length} offered.</p>
            {fresh.options.length === 0 && <p>No change to one or two wires clears every rule. Free a wire, or lower a load by hand.</p>}
            {fresh.options.map((o) => (
              <div className="option" key={o.id}>
                <span><b>{o.title}</b><br />{o.result}. {o.grams >= 0 ? "Adds" : "Saves"} {Math.abs(o.grams).toFixed(0)} g of copper.{" "}
                  <em>{o.by === "model" ? `Proposed by ${fresh.source}, checked by the solver` : "Found by rule search, no model"}</em></span>
                <button disabled={busy} onClick={() => applyFix(o.id)}>Apply fix</button>
              </div>
            ))}
          </>}
        </section>
      )}

      <div className="panes">
        {(["harness", "payload"] as const).map((s) => <Pane key={s} link={links[s]} selected={selected[s]} onSelect={(k) => pick(s, k)} />)}
      </div>

      <section className="card log" aria-label="Revisions">
        <h2>Revisions</h2>
        {state.log.length === 0 ? <p>No edits yet. Revision 1 is the sample drawing.</p>
          : <ul>{state.log.map((l) => <li key={l.rev}><b>{l.rev}</b> <span className={l.seat}>{SEATS[l.seat]}</span> {l.text}</li>)}</ul>}
        <p>Open this page's address in another window, or send it to a colleague, to edit the same drawing. The rover, its loads and its limits are invented.</p>
      </section>
    </main>
  );
}
