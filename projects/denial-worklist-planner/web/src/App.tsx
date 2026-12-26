import { useCallback, useEffect, useRef, useState } from "react";

import ClaimDetail from "./Detail";
import PasteCheck from "./Paste";
import { get, post } from "./api";
import { batchKeys } from "./batchkeys";
import type { Batch, BatchResult, Board, Row } from "./types";
import { BUCKET_LABEL, clock, daysLeft, exact, money, reasonCode } from "./view";

const BUCKET_ORDER = ["deadline", "workable", "negative", "not_workable", "expired"] as const;

function Tiles({ board }: { board: Board }) {
  const tile = (bucket: (typeof BUCKET_ORDER)[number]) => {
    const value = board.buckets[bucket] ?? { claims: 0, allowed_cents: 0, expected_cents: 0 };
    return (
      <div className={`tile tile-${bucket}`} key={bucket}>
        <div className="tile-label">{BUCKET_LABEL[bucket]}</div>
        <div className="tile-value">{value.claims}</div>
        <div className="tile-note">
          {bucket === "expired" || bucket === "not_workable"
            ? `${money(value.allowed_cents)} billed, not collectable`
            : bucket === "negative"
              ? `${money(-value.expected_cents)} less than the biller time costs`
              : `${money(value.expected_cents)} expected after biller time`}
        </div>
      </div>
    );
  };
  return <div className="tiles" aria-label="Buckets">{BUCKET_ORDER.map(tile)}</div>;
}

export default function App() {
  const [board, setBoard] = useState<Board | null>(null);
  const [hours, setHours] = useState("6");
  const [rate, setRate] = useState("52.00");
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<number | null>(null);
  const [batchResult, setBatchResult] = useState<BatchResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const keys = useRef(batchKeys());

  const rateCents = Math.round(Number(rate.replace(/[^0-9.]/g, "")) * 100) || 0;
  const hoursValue = Number(hours) || 0;
  // The same limits the API holds. Outside them there is no plan, so there is nothing to download.
  const canPlan = rateCents >= 500 && rateCents <= 50000 && hoursValue >= 0 && hoursValue <= 24;

  const load = useCallback(async () => {
    try {
      const data = await get<Board>(
        `/api/board?hours=${hoursValue}&rate_cents=${rateCents}&q=${encodeURIComponent(query)}`,
      );
      setBoard(data);
      setNote("");
    } catch (error) {
      setNote(error instanceof Error ? error.message : "The board could not be read.");
    }
  }, [hoursValue, rateCents, query]);

  useEffect(() => {
    const timer = setTimeout(load, 150);
    return () => clearTimeout(timer);
  }, [load]);

  const workBatch = async (batch: Batch) => {
    const name = `${batch.payer_id}:${reasonCode(batch.carc, batch.rarc)}`;
    setBusy(true);
    try {
      const result = await post<BatchResult>("/api/batches/work", {
        payer_id: batch.payer_id, carc: batch.carc, rarc: batch.rarc,
      }, { "Idempotency-Key": keys.current.take(name) });
      setBatchResult(result);
      await load();
    } catch (error) {
      setNote(error instanceof Error ? error.message : "The batch could not be worked.");
    } finally {
      keys.current.done(name);
      setBusy(false);
    }
  };

  const reset = async () => {
    setBusy(true);
    try {
      await post("/api/reset");
      keys.current.clear();
      setSelected(null);
      setBatchResult(null);
      setQuery("");
      await load();
    } finally {
      setBusy(false);
    }
  };

  if (!board) {
    return (
      <main>
        <p className="loading">{note || "Reading the worklist..."}</p>
      </main>
    );
  }

  const plan = board.plan;

  return (
    <main>
      <header>
        <div>
          <h1>Denial worklist</h1>
          <p className="lede">
            {board.open_claims} denied and rejected claims are open. This plans one biller&apos;s
            day: what to work now, what loses its appeal window if nobody does, and what is not
            worth the minutes.
          </p>
        </div>
        <button className="ghost" onClick={reset} disabled={busy}>
          Reset sample data
        </button>
      </header>

      {note && <p className="note" role="alert">{note}</p>}

      <section className="card" aria-label="Capacity today">
        <h2>Capacity today</h2>
        <div className="inputs">
          <label>
            Biller hours today
            <input
              type="number" min={0} max={24} step={0.25} value={hours}
              onChange={(event) => setHours(event.target.value)}
            />
          </label>
          <label>
            Biller cost per hour
            <input
              type="text" inputMode="decimal" value={rate}
              onChange={(event) => setRate(event.target.value)}
            />
          </label>
          {canPlan ? (
            <a className="button" href={`/api/plan/export?hours=${hoursValue}&rate_cents=${rateCents}`}>
              Download the plan
            </a>
          ) : (
            <span className="button off" aria-disabled="true" title="Correct the hours or the rate first">
              Download the plan
            </span>
          )}
        </div>
        <p className="advice">{plan.advice}</p>
        <dl className="plan-figures">
          <div><dt>In the plan</dt><dd>{plan.claims_selected} claims</dd></div>
          <div><dt>Biller time used</dt><dd>{clock(plan.minutes_used)}</dd></div>
          <div><dt>Expected recovery</dt><dd>{money(plan.expected_cents)}</dd></div>
          <div>
            <dt>Loses its window in {board.deadline_days} days</dt>
            <dd>{plan.expiring_unworked_claims} claims, {money(plan.expiring_unworked_cents)}</dd>
          </div>
        </dl>
      </section>

      <Tiles board={board} />

      <div className={`split ${selected === null ? "alone" : ""}`}>
        <section className="card" aria-label="Open claims">
          <h2>Open claims</h2>
          <label className="find">
            Find a claim
            <input
              type="search" placeholder="patient, claim number, reason code or CPT"
              value={query} onChange={(event) => setQuery(event.target.value)}
            />
          </label>
          <p className="hint">
            {board.shown} of {board.open_claims} open claims match
            {board.shown > board.rows.length && `, showing the first ${board.rows.length}`}.
            Closing appeal windows first, then dollars recovered per biller hour. A green edge
            marks the claims today&apos;s hours reach. Press a claim number to see why the payer
            refused it and what it will accept.
          </p>
          <div className="scroll">
            <table className="claims">
              <thead>
                <tr>
                  <th>Claim</th><th>Patient</th><th>Reason and payer</th>
                  <th className="n">Allowed</th><th className="n">Window</th>
                  <th>Correction</th><th className="n">Min</th>
                  <th className="n">Expected</th><th className="n">Per hour</th>
                </tr>
              </thead>
              <tbody>
                {board.rows.map((row: Row) => (
                  <tr
                    key={row.id}
                    className={`${row.id === selected ? "picked" : ""} ${row.in_plan ? "in-plan" : ""}`}
                    onClick={() => setSelected(row.id)}
                  >
                    <td>
                      <button className="link">{row.claim_number}</button>
                      <span className={`chip chip-${row.bucket}`}>{BUCKET_LABEL[row.bucket]}</span>
                    </td>
                    <td>{row.patient}</td>
                    <td>
                      <code title={row.reason}>{reasonCode(row.carc, row.rarc)}</code>
                      <br /><span className="hint">{row.payer}</span>
                    </td>
                    <td className="n">{exact(row.allowed_cents)}</td>
                    <td className="n">{daysLeft(row.days_left)}</td>
                    <td>
                      {row.fix_label}
                      {row.needs_person && (
                        <span className="chip chip-person" title="Bulk work will not touch this; open the claim and decide">
                          a person
                        </span>
                      )}
                      {!row.fix_matches_edits && (
                        <span className="chip chip-negative" title="The reason code and the open edits disagree">
                          read the remark
                        </span>
                      )}
                    </td>
                    <td className="n">{row.minutes}</td>
                    <td className="n">{exact(row.expected_cents)}</td>
                    <td className="n">{money(row.yield_cents_per_hour)}</td>
                  </tr>
                ))}
                {board.rows.length === 0 && (
                  <tr><td colSpan={9}>Nothing matches that search.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </section>

        {selected !== null && (
          <div className="detail-column">
            <ClaimDetail
              claimId={selected}
              rateCents={rateCents}
              onClose={() => setSelected(null)}
              onChanged={load}
            />
          </div>
        )}
      </div>

      <section className="card" aria-label="Work in bulk">
        <h2>Work in bulk</h2>
        <p className="hint">
          One payer, one reason code, one correction the practice already holds the right answer
          for. Claims with any other open edit are held back and named.
        </p>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Payer</th><th>Reason</th><th>Correction</th><th className="n">Claims</th>
                <th className="n">Time</th><th className="n">Expected</th><th className="n">Will hold</th><th />
              </tr>
            </thead>
            <tbody>
              {board.batches.map((batch) => (
                <tr key={`${batch.payer_id}-${batch.carc}-${batch.rarc}`}>
                  <td>{batch.payer}</td>
                  <td><code>{reasonCode(batch.carc, batch.rarc)}</code> {batch.reason}</td>
                  <td>{batch.fix_label}<br /><span className="hint">from {batch.source}</span></td>
                  <td className="n">{batch.claims}</td>
                  <td className="n">{clock(batch.minutes)}</td>
                  <td className="n">{money(batch.expected_cents)}</td>
                  <td className="n">{batch.blocked}</td>
                  <td>
                    <button onClick={() => workBatch(batch)} disabled={busy}>Work this batch</button>
                  </td>
                </tr>
              ))}
              {board.batches.length === 0 && (
                <tr><td colSpan={8}>No reason code has three or more claims a bulk correction fits.</td></tr>
              )}
            </tbody>
          </table>
        </div>
        {batchResult && (
          <div className="result">
            <h3>
              {batchResult.fix_label} on {batchResult.reason_key}:
              {" "}{batchResult.applied_count} submitted, {batchResult.held_count} held
              {batchResult.replayed && " (already applied, nothing was submitted twice)"}
            </h3>
            {batchResult.held.length > 0 && (
              <ul>
                {batchResult.held.map((held) => (
                  <li key={held.id}>
                    <button className="link" onClick={() => setSelected(held.id)}>
                      {held.claim_number}
                    </button>{" "}
                    {held.patient} — <code>{held.code}</code> {held.message}
                  </li>
                ))}
              </ul>
            )}
            <button className="ghost" onClick={() => setBatchResult(null)}>Hide this result</button>
          </div>
        )}
      </section>

      <PasteCheck hours={hoursValue} rateCents={rateCents} />

      <footer>
        Invented claims, patients, payers and providers. The board was drawn for {board.today}.
      </footer>
    </main>
  );
}
