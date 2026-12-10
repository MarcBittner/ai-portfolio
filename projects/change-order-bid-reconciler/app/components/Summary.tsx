import type { Report } from "@/lib/reconcile";
import { money } from "./format";

export function Summary({ report }: { report: Report }) {
  const tiles = [
    ["Original bid", money(report.bidCents), ""],
    ["Approved changes", money(report.approvedCents), ""],
    ["Waiting for approval", money(report.pendingCents), ""],
    ["Installed, not authorized", money(report.atRiskCents), report.atRiskCents ? "bad" : "good"],
  ];
  return (
    <div className="tiles">
      {tiles.map(([label, value, tone]) => (
        <div key={label} className={`tile ${tone}`}>
          <span>{label}</span>
          <strong>{value}</strong>
        </div>
      ))}
    </div>
  );
}
