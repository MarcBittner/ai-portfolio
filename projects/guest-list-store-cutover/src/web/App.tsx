import { useDeferredValue, useEffect, useMemo, useRef, useState } from "react";
import { DEFAULT_SETTINGS, DEFAULT_TEAM } from "../shared/fixes.ts";
import { shortDate } from "../shared/explain.ts";
import { advise } from "../shared/planner.ts";
import { horizon } from "../shared/rules.ts";
import type { Engineer, Evidence, FixId, Settings } from "../shared/types.ts";
import { ApiError, call } from "./api.ts";
import type { Reply } from "./api.ts";
import { Board } from "./Board.tsx";
import { FixPlan } from "./FixPlan.tsx";
import { OwnExport } from "./OwnExport.tsx";
import { Rules, Team } from "./Inputs.tsx";
import { WeddingPanel } from "./WeddingPanel.tsx";

interface Notice { good: boolean; text: string; at: "top" | "ship" }

function Note({ notice, onClose }: { notice: Notice; onClose: () => void }) {
  const ref = useRef<HTMLParagraphElement>(null);
  // On a phone the button that was pressed can be far from the place where the answer appears.
  useEffect(() => { ref.current?.scrollIntoView({ block: "nearest" }); }, [notice]);
  return <p ref={ref} className={`notice ${notice.good ? "good" : "bad"}`} role="status">{notice.text} <button className="link" onClick={onClose}>Close</button></p>;
}
const plural = (n: number): string => `${n} ${n === 1 ? "wedding" : "weddings"}`;

export function App() {
  const [sample, setSample] = useState<Evidence | null>(null);
  const [own, setOwn] = useState<Evidence | null>(null);
  const [sql, setSql] = useState<Record<string, string>>({});
  const [team, setTeam] = useState<Engineer[]>(DEFAULT_TEAM);
  const [settings, setSettings] = useState<Settings>(DEFAULT_SETTINGS);
  const [selected, setSelected] = useState<FixId[]>([]);
  const [open, setOpen] = useState<string | null>(null);
  const [importing, setImporting] = useState(false);
  const [notice, setNotice] = useState<Notice | null>(null);
  const [busy, setBusy] = useState(false);

  /** Runs a call, shows its answer or its refusal, and returns the refusal's detail. */
  const act = async (path: string, body: unknown, say: (r: Reply) => string, at: Notice["at"] = "top"): Promise<Record<string, unknown> | null> => {
    setBusy(true);
    setNotice(null);
    try {
      const reply = await call(path, body);
      setSample(reply.board);
      if (reply.sql) setSql(reply.sql);
      const text = say(reply);
      setNotice(text ? { good: true, text, at } : null);
      return null;
    } catch (error) {
      setNotice({ good: false, text: (error as Error).message, at });
      if (sample) await call("/api/board").then((r) => setSample(r.board)).catch(() => undefined);
      return error instanceof ApiError ? error.detail : {};
    } finally {
      setBusy(false);
    }
  };
  const load = () => act("/api/board", undefined, () => "");
  useEffect(() => { void load(); }, []);
  useEffect(() => {
    // Visitors share the sample, so it may have changed while this tab was in the background.
    const refresh = () => { call("/api/board").then((r) => setSample(r.board)).catch(() => undefined); };
    window.addEventListener("focus", refresh);
    return () => window.removeEventListener("focus", refresh);
  }, []);

  const evidence = own ?? sample;
  const inputs = useDeferredValue(useMemo(() => ({
    evidence, settings, team: team.map((p, i) => (p.name.trim() ? p : { ...p, name: `Person ${i + 1}` })),
  }), [evidence, team, settings]));
  const advice = useMemo(
    () => (inputs.evidence ? advise(inputs.evidence, inputs.team, inputs.settings) : null), [inputs]);

  if (!evidence || !advice || !inputs.evidence) {
    return (
      <main className="loading">
        <h1>Guest list cutover</h1>
        {notice ? <><p className="notice bad" role="alert">{notice.text}</p><button onClick={() => void load()}>Try again</button></>
          : <p>Replaying the change queue in Postgres…</p>}
      </main>
    );
  }

  const shown = inputs.evidence;
  const moved = shown.weddings.filter((w) => w.store === "postgres");
  const split = shown.weddings.filter((w) => w.split.length);
  const stops = advice.fixes.filter((f) => f.verdict === "stop");
  const short = advice.fixes.filter((f) => f.verdict === "short");
  const openWedding = shown.weddings.find((w) => w.id === open);
  const jobs = advice.plan.steps.filter((s) => s.liveOn !== null);

  const move = () => act("/api/moves",
    { weddings: advice.today, freezeDays: settings.freezeDays, phoneWindow: settings.phoneWindow },
    (r) => `${plural(r.moved!.length)} now read from Postgres.${r.refused!.map((x) => ` ${x.couple} stayed: ${x.reason}.`).join("")}`);
  const ship = async () => {
    const detail = await act("/api/ship", { fixes: selected }, () => "Shipped. The queue was replayed with the fix, and the board shows the new result.", "ship");
    if (!detail) setSelected([]);
    else if (Array.isArray(detail.shipWith)) setSelected([...new Set([...selected, ...(detail.shipWith as FixId[])])]);
  };

  return (
    <>
      <header className="top">
        <strong>Guest list cutover</strong>
        <span>{shortDate(shown.asOf)} · {shown.weddings.length - moved.length} on Firebase, {moved.length} on Postgres</span>
        <div className="row">
          <button onClick={() => setImporting(true)}>Use my own export</button>
          {own ? <button onClick={() => { setOwn(null); setOpen(null); }}>Back to the sample</button>
            : <button disabled={busy} onClick={() => {
              setTeam(DEFAULT_TEAM); setSettings(DEFAULT_SETTINGS); setSelected([]); setOpen(null);
              void act("/api/reset", {}, () => "The sample is back to Monday morning.");
            }}>Reset sample data</button>}
        </div>
      </header>

      <main>
        <section className="answer">
          <h1>Which weddings can read their guest list from Postgres this week?</h1>
          <p className="lead">For the lead of a back-end team that is moving guest lists from Firebase to Postgres. A wedding may move only when both stores hold the same list. If it moves too early, the caterer gets the wrong headcount.{!own && " All names here are invented."}</p>
          <p className="verdict">
            <b>{advice.today.length} can move today.</b>{" "}
            {advice.later.length > 0 && <>{advice.later.length} more by {horizon(shown.asOf)}. </>}
            {shown.weddings.length - moved.length - advice.today.length - advice.later.length > 0
              && <>{shown.weddings.length - moved.length - advice.today.length - advice.later.length} wait.</>}
          </p>
          <ul className="orders">
            {stops.map((f) => <li key={f.fix.id}><b>Stop “{f.fix.name}”.</b> {f.reason}{advice.stayCost > 0 && ` Finishing it first costs ${plural(advice.stayCost)} this week.`}</li>)}
            {jobs.length > 0 && <li><b>Start:</b> {jobs.map((s) => `${s.owner}${s.partner ? ` with ${s.partner}` : ""} on “${advice.fixes.find((f) => f.fix.id === s.fix)!.fix.name}”`).join(", ")}.</li>}
            {short.map((f) => <li key={f.fix.id}><b>Missing hands on “{f.fix.name}”.</b> {f.reason}</li>)}
          </ul>
          {own ? <p className="small">This is your export. It was checked in temporary tables and not stored. The team and rules below are not in it, so set them to yours. Moving and shipping work on the sample only.</p>
            : <div className="row">
              <button className="primary" disabled={busy || !advice.today.length} onClick={() => void move()}>{advice.today.length ? `Move ${plural(advice.today.length)}` : "Nothing to move today"}</button>
              <button disabled={busy} onClick={() => void act("/api/reconnect", {}, (r) =>
                `${plural(r.weddings!.length)} received an answer from an old phone that had been offline since before the move.`)}>Reconnect old phones</button>
              <span className="small">After a move, the second button brings back phones that were offline, with answers the move did not know about.</span>
            </div>}
          {notice?.at === "top" && <Note notice={notice} onClose={() => setNotice(null)} />}
          {split.length > 0 && <div className="notice bad" role="alert">
            <b>{split.length === 1 ? "A moved wedding has" : `${split.length} moved weddings have`} two different guest lists.</b> An old app wrote to Firebase, and the website now reads Postgres.
            <div className="row">{split.map((w) => <button key={w.id} onClick={() => setOpen(w.id)}>Settle {w.couple}</button>)}</div>
          </div>}
        </section>

        <div className="columns">
          <Board evidence={shown} advice={advice} settings={inputs.settings} onOpen={setOpen} />
          <div className="side">
            <FixPlan advice={advice} settings={settings} sql={sql} canShip={!own} busy={busy} selected={selected}
              onSelect={setSelected} onSettings={setSettings} onShip={() => void ship()} asOf={shown.asOf}
              notice={notice?.at === "ship" && <Note notice={notice} onClose={() => setNotice(null)} />} />
            <Team team={team} sole={advice.soleExperts} onChange={setTeam} />
            <Rules settings={settings} onChange={setSettings} />
          </div>
        </div>
      </main>

      {openWedding && <WeddingPanel key={openWedding.id} wedding={openWedding} evidence={shown} advice={advice} settings={inputs.settings}
        busy={busy} notice={notice && !notice.good ? notice.text : null} onClose={() => setOpen(null)}
        onSettle={async (action, choices) => {
          const failed = await act(`/api/weddings/${encodeURIComponent(openWedding.id)}/settle`, { action, choices }, () =>
            action === "carry" ? `${openWedding.couple}: both stores hold the same list again.` : `${openWedding.couple} reads from Firebase again, with the settled list.`);
          if (!failed) setOpen(null);
        }} />}
      {importing && <OwnExport onClose={() => setImporting(false)} onChecked={(board) => {
        setOwn(board); setOpen(null); setImporting(false); setNotice(null); setSelected([]);
      }} />}
    </>
  );
}
