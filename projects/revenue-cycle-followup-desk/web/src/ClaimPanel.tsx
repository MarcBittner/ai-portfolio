import { useEffect, useRef, useState } from "react";
import { ClaimDetail, get, money, post, when } from "./api";
import { LABELS } from "./Worklist";

const BUTTONS: Record<string, string> = {
  take: "Take this claim",
  note: "Add note",
  rebill: "Send rebill request to billing",
  request_writeoff: "Ask for write-off",
  approve_writeoff: "Approve write-off",
  reject_writeoff: "Reject write-off",
};

export function ClaimPanel({
  claimNo,
  version,
  onClose,
  run,
}: {
  claimNo: string;
  version: number;
  onClose: () => void;
  run: (work: () => Promise<unknown>) => Promise<void>;
}) {
  const [claim, setClaim] = useState<ClaimDetail | null>(null);
  const [note, setNote] = useState("");
  const panel = useRef<HTMLElement>(null);

  useEffect(() => {
    get<ClaimDetail>(`claims/${claimNo}`).then(setClaim).catch(() => setClaim(null));
  }, [claimNo, version]);
  useEffect(() => {
    panel.current?.scrollIntoView({ block: "nearest" });
  }, [claim?.claimNo]);

  if (!claim) return null;
  const offered = claim.actions.filter((a) => !a.action.endsWith("_writeoff") || a.action === "request_writeoff" || claim.followUp === "writeoff_pending");
  const blocked = [...new Set(offered.map((a) => a.blocked).filter(Boolean))];

  return (
    <aside className="panel" ref={panel}>
      <div className="row spread">
        <h2>
          {claim.claimNo} · {claim.facility} · {claim.payer}
        </h2>
        <button className="quiet" onClick={onClose}>
          Close
        </button>
      </div>
      <p>
        Billed {money(claim.billedCents)}, expected {money(claim.expectedCents)}, paid {money(claim.paidCents)}, <b>open {money(claim.openCents)}</b>. {LABELS[claim.position]}
        {claim.reasonCode ? `: ${claim.reasonCode} ${claim.reason}` : ""}. Follow-up: {LABELS[claim.followUp]}, {claim.owner ?? "no owner"}.
      </p>
      <p className="muted">
        {claim.remits.length
          ? claim.remits.map((r) => `${r.remitNo}: ${money(r.paidCents)} posted ${r.postedOn.slice(0, 10)} (batch ${r.batchId})`).join(" · ")
          : "No remittance has arrived for this claim."}
      </p>
      <label className="block">
        Note
        <input value={note} onChange={(e) => setNote(e.target.value)} placeholder="What did you find?" maxLength={400} />
      </label>
      <div className="row">
        {offered.map((a) => (
          <button
            key={a.action}
            disabled={!!a.blocked}
            title={a.blocked ?? ""}
            onClick={() =>
              run(async () => {
                await post(`claims/${claimNo}/actions`, { action: a.action, note });
                setNote("");
              })
            }
          >
            {BUTTONS[a.action]}
          </button>
        ))}
      </div>
      {blocked.map((b) => (
        <p key={b} className="muted">
          {b}
        </p>
      ))}
      <p className="muted">Charges and codes are corrected in the billing system. This desk sends it a request and keeps the record.</p>
      <h3>History of this claim</h3>
      <ul className="history">
        {claim.history.map((h) => (
          <li key={h.seq}>
            <b>{h.actor}</b> {when(h.at)}: {h.detail}
          </li>
        ))}
        {!claim.history.length && <li className="muted">Nothing yet.</li>}
      </ul>
    </aside>
  );
}
