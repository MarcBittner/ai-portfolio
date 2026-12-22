import { useState } from "react";
import { Claim, money } from "./api";

export const LABELS: Record<string, string> = {
  denied: "Denied",
  underpaid: "Short paid",
  no_response: "No payer response",
  awaiting: "Awaiting payer",
  paid: "Paid",
  written_off: "Written off",
  none: "Not started",
  working: "In progress",
  rebill_requested: "Rebill requested",
  writeoff_pending: "Write-off waiting",
};

const WORK = ["denied", "underpaid", "no_response"];

export function Worklist({ claims, selected, onSelect }: { claims: Claim[]; selected: string | null; onSelect: (claimNo: string) => void }) {
  const [filter, setFilter] = useState("all");
  const [reason, setReason] = useState("");
  const open = claims.filter((c) => WORK.includes(c.position) && c.openCents > 0);
  const sum = (list: Claim[]) => list.reduce((s, c) => s + c.openCents, 0);
  const reasons = [...new Set(open.map((c) => c.reasonCode).filter(Boolean) as string[])]
    .map((code) => {
      const list = open.filter((c) => c.reasonCode === code);
      return { code, text: list[0].reason!, count: list.length, cents: sum(list) };
    })
    .sort((a, b) => b.cents - a.cents);
  const rows = open
    .filter((c) => (filter === "all" || c.position === filter) && (!reason || c.reasonCode === reason))
    .sort((a, b) => a.daysToDeadline - b.daysToDeadline || b.openCents - a.openCents);

  const tile = (key: string, label: string) => {
    const list = key === "all" ? open : open.filter((c) => c.position === key);
    return (
      <button
        key={key}
        className={filter === key && !reason ? "tile on" : "tile"}
        onClick={() => {
          setFilter(key);
          setReason("");
        }}
      >
        <span>{label}</span>
        <strong>{money(sum(list))}</strong>
        <small>{list.length} claims</small>
      </button>
    );
  };

  return (
    <section>
      <div className="tiles">
        {tile("all", "Open balance to follow up")}
        {WORK.map((key) => tile(key, LABELS[key]))}
      </div>
      <h2>Why money is stuck</h2>
      <ul className="bars">
        {reasons.map((r) => (
          <li key={r.code}>
            <button
              className={reason === r.code ? "bar on" : "bar"}
              onClick={() => {
                setReason(reason === r.code ? "" : r.code);
                setFilter("all");
              }}
            >
              <span>
                {r.code} {r.text} ({r.count})
              </span>
              <span className="meter">
                <i style={{ width: `${(r.cents / reasons[0].cents) * 100}%` }} />
              </span>
              <b>{money(r.cents)}</b>
            </button>
          </li>
        ))}
      </ul>
      <h2>Worklist, closest filing deadline first</h2>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Claim</th>
              <th>Facility and payer</th>
              <th>Problem</th>
              <th className="num">Open</th>
              <th className="num">Days left to file</th>
              <th>Follow-up</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((c) => (
              <tr key={c.claimNo} className={selected === c.claimNo ? "on" : ""}>
                <td>
                  <button className="link" onClick={() => onSelect(c.claimNo)}>
                    {c.claimNo}
                  </button>
                </td>
                <td>
                  {c.facility}
                  <small>{c.payer}</small>
                </td>
                <td>
                  {LABELS[c.position]}
                  <small>{c.reasonCode ? `${c.reasonCode} ${c.reason}` : ""}</small>
                </td>
                <td className="num">{money(c.openCents)}</td>
                <td className={c.daysToDeadline <= 14 ? "num urgent" : "num"}>{c.daysToDeadline}</td>
                <td>
                  {LABELS[c.followUp]}
                  <small>{c.owner ?? "No owner"}</small>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
