import { useCallback, useEffect, useState } from "react";

import { get, post } from "./api";
import type { Detail, Triage } from "./types";
import { clock, daysLeft, exact, money, percent, reasonCode } from "./view";

type Props = {
  claimId: number;
  rateCents: number;
  onClose: () => void;
  onChanged: () => void;
};

export default function ClaimDetail({ claimId, rateCents, onClose, onChanged }: Props) {
  const [claim, setClaim] = useState<Detail | null>(null);
  const [triage, setTriage] = useState<Triage | null>(null);
  const [npi, setNpi] = useState("");
  const [auth, setAuth] = useState("");
  const [reason, setReason] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      setClaim(await get<Detail>(`/api/claims/${claimId}?rate_cents=${rateCents}`));
    } catch (error) {
      setNote(error instanceof Error ? error.message : "That claim could not be read.");
    }
  }, [claimId, rateCents]);

  useEffect(() => {
    setTriage(null);
    setNote("");
    setNpi("");
    setAuth("");
    setReason("");
    load();
  }, [load]);

  const act = async (work: () => Promise<unknown>) => {
    setBusy(true);
    setNote("");
    try {
      await work();
      await load();
      onChanged();
    } catch (error) {
      setNote(error instanceof Error ? error.message : "That did not work.");
      await load();
      onChanged();
    } finally {
      setBusy(false);
    }
  };

  if (!claim) {
    return (
      <section className="card">
        <p className="note">{note || "Reading the claim..."}</p>
        <button className="ghost" onClick={onClose}>Close</button>
      </section>
    );
  }

  const errors = claim.findings.filter((finding) => finding.severity === "error");
  const classes = new Set(errors.map((finding) => finding.fix_class));
  const score = claim.score;

  return (
    <section className="card detail" aria-label="One claim">
      <div className="detail-head">
        <h2>
          {claim.claim_number}
          <span className="chip">{claim.claim_type}</span>
          {claim.status !== "open" && <span className="chip chip-done">{claim.status.replace("_", " ")}</span>}
        </h2>
        <button className="ghost" onClick={onClose}>Close</button>
      </div>

      {note && <p className="note" role="alert">{note}</p>}

      <dl className="facts">
        <div><dt>Patient</dt><dd>{claim.patient.name}, born {claim.patient.dob}</dd></div>
        <div><dt>Payer</dt><dd>{claim.payer}</dd></div>
        <div><dt>Date of service</dt><dd>{claim.dos}</dd></div>
        <div><dt>Denied</dt><dd>{claim.denial_date}, {daysLeft(score.days_left)}</dd></div>
        <div><dt>Billed / allowed</dt><dd>{exact(claim.billed_cents)} / {exact(claim.allowed_cents)}</dd></div>
        <div><dt>Rendering provider</dt><dd>{claim.provider.name}</dd></div>
      </dl>

      <h3>Why the payer refused it</h3>
      <p>
        <code>{reasonCode(claim.carc, claim.rarc)}</code> {claim.reason}
      </p>
      <pre className="remark">{claim.remark}</pre>

      <h3>What the plan expects</h3>
      <p>
        {score.bucket_reason}. The practice overturned {score.appeals_overturned} of its last{" "}
        {score.appeals_worked} appeals on <code>{claim.reason_key}</code>{" "}
        ({percent(score.overturn_rate)}). At {clock(score.minutes)} of biller time this claim is
        worth {exact(score.expected_cents)}, or {money(score.yield_cents_per_hour)} per biller hour.
      </p>

      <h3>The payer&apos;s own words</h3>
      {triage ? (
        <div className={`triage ${triage.accepted ? "triage-ok" : "triage-fallback"}`}>
          <p>
            <strong>{triage.source}</strong> points to <strong>{triage.fix_label}</strong>
            {triage.field && <> on <code>{triage.field}</code></>}.
            {triage.why && ` ${triage.why}`}
          </p>
          <p className="hint">{triage.checked}</p>
        </div>
      ) : (
        <p className="hint">
          The reason code is generic. Read the sentence the payer sent with it and see whether it
          names a correction this claim really needs.
        </p>
      )}
      <button
        onClick={() => act(async () => setTriage(await post<Triage>(`/api/claims/${claimId}/triage`)))}
        disabled={busy}
      >
        Read the payer&apos;s remark
      </button>

      <h3>Open edits ({errors.length})</h3>
      <ul className="findings">
        {claim.findings.map((finding) => (
          <li key={finding.code + finding.field} className={`finding-${finding.severity}`}>
            <code>{finding.code}</code> {finding.message}
          </li>
        ))}
        {claim.findings.length === 0 && <li>The claim passes every edit.</li>}
      </ul>

      {claim.status === "open" && (
        <>
          <h3>Correct it</h3>
          {classes.has("npi") && (
            <div className="fix">
              <label>
                Rendering provider NPI
                <input
                  value={npi} onChange={(event) => setNpi(event.target.value)}
                  placeholder={claim.rendering_npi || "empty on the claim"} maxLength={10}
                />
              </label>
              <button
                disabled={busy || !npi.trim()}
                onClick={() => act(() => post(`/api/claims/${claimId}/field`,
                  { field: "rendering_npi", value: npi.trim() }))}
              >
                Set the NPI
              </button>
              {claim.provider.directory_npi && (
                <button
                  className="ghost" disabled={busy}
                  onClick={() => setNpi(claim.provider.directory_npi as string)}
                >
                  Use {claim.provider.directory_npi} from the directory
                </button>
              )}
            </div>
          )}

          {classes.has("auth") && (
            <div className="fix">
              <label>
                Prior authorisation number
                <input
                  value={auth} onChange={(event) => setAuth(event.target.value)}
                  placeholder="AUTH-00000" maxLength={30}
                />
              </label>
              <button
                disabled={busy || !auth.trim()}
                onClick={() => act(() => post(`/api/claims/${claimId}/field`,
                  { field: "prior_auth", value: auth.trim() }))}
              >
                Attach the authorisation
              </button>
            </div>
          )}

          {classes.has("coverage") && (
            <div className="fix">
              <p className="hint">
                Only coverage held for {claim.patient.name} can be chosen. The claim is on{" "}
                {claim.coverage ? claim.coverage.member_id : "no coverage"} now.
              </p>
              <ul className="coverages">
                {claim.coverages.map((coverage) => {
                  const onClaim = claim.coverage?.id === coverage.id;
                  return (
                    <li key={coverage.id} className={onClaim ? "picked" : ""}>
                      <div className="coverage-head">
                        <code>{coverage.member_id}</code>
                        <span className="chip">{coverage.relationship}</span>
                        {onClaim && <span className="chip chip-done">on this claim now</span>}
                      </div>
                      <div className="coverage-fact">{coverage.payer_name}</div>
                      <div className="coverage-fact">
                        Subscriber {coverage.subscriber_name}, born {coverage.subscriber_dob}
                      </div>
                      <div className="coverage-fact">
                        Active {coverage.active_from} to {coverage.active_to ?? "open"}, checked{" "}
                        {coverage.verified_on ?? "never"}
                      </div>
                      <button
                        disabled={busy || onClaim}
                        onClick={() => act(() => post(`/api/claims/${claimId}/coverage`,
                          { coverage_id: coverage.id }))}
                      >
                        Use this coverage
                      </button>
                    </li>
                  );
                })}
              </ul>
            </div>
          )}

          <div className="fix row">
            <button
              disabled={busy}
              onClick={() => act(() => post(`/api/claims/${claimId}/resubmit`))}
            >
              Resubmit this claim
            </button>
            <label>
              Write-off reason
              <input
                value={reason} onChange={(event) => setReason(event.target.value)}
                placeholder="why this will never be collected" maxLength={120}
              />
            </label>
            <button
              className="ghost" disabled={busy || reason.trim().length < 3}
              onClick={() => act(() => post(`/api/claims/${claimId}/write-off`,
                { reason: reason.trim() }))}
            >
              Write it off
            </button>
          </div>
        </>
      )}

      {claim.status_note && <p className="note">{claim.status_note}</p>}

      <h3>Service lines</h3>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>#</th><th>CPT</th><th>Modifiers</th><th className="n">Units</th>
              <th className="n">Limit</th><th>Place</th><th>Points at</th><th className="n">Charge</th>
            </tr>
          </thead>
          <tbody>
            {claim.lines.map((line) => (
              <tr key={line.position}>
                <td>{line.position}</td>
                <td><code>{line.cpt}</code> {line.description}</td>
                <td>{line.modifiers.join(", ") || "none"}</td>
                <td className="n">{line.units}</td>
                <td className="n">{line.mue_limit ?? "?"}</td>
                <td>{line.pos}</td>
                <td>{line.dx_pointers.join(", ")}</td>
                <td className="n">{exact(line.charge_cents)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="hint">
        Diagnoses: {claim.diagnoses.map((d) => `${d.position} ${d.code}`).join(", ") || "none"}
      </p>

      <h3>What happened to this claim</h3>
      <ul className="audit">
        {claim.audit.map((entry, index) => (
          <li key={index}>
            <span className="when">{entry.at}</span> {entry.action}: {entry.detail}
          </li>
        ))}
        {claim.audit.length === 0 && <li>Nothing yet.</li>}
      </ul>
    </section>
  );
}
