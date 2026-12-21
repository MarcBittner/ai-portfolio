import type { BatchId, RawAds, RawCrm, RawTimesheet, SourceId } from "./schemas";

export const CLIENTS = ["Northwind Foods", "Harbor Bank", "Lumen Health", "Atlas Outdoor", "Pine Street Media"];
const STAGES = ["Open", "Closed Won", "Closed Lost"];

function rng(seed: number) {
  let s = seed >>> 0;
  return () => {
    s = (Math.imul(s, 1664525) + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

const money = (n: number) => `$${n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const ts = (day: number, hour: number) => `2026-0${1 + Math.floor(day / 28)}-${String((day % 28) + 1).padStart(2, "0")}T${String(hour).padStart(2, "0")}:00:00Z`;

export type Exports = { crm: RawCrm[]; ads: RawAds[]; timesheets: RawTimesheet[] };

export function exportBatch(batch: BatchId): Exports {
  const r = rng(7);
  const crm: RawCrm[] = [];
  const ads: RawAds[] = [];
  const timesheets: RawTimesheet[] = [];
  for (let i = 0; i < 40; i++) {
    const client = CLIENTS[i % CLIENTS.length];
    const amount = Math.round((5000 + r() * 90000) * 100) / 100;
    const stage1 = STAGES[Math.floor(r() * 3)];
    const row: RawCrm = { "Deal ID": `D-${1000 + i}`, Client: client, Amount: money(amount), Stage: stage1, "Updated At": ts(i % 40, 9) };
    if (batch === "export-2") {
      if (i % 4 === 0) row.Stage = "Closed Won", row["Updated At"] = ts(45 + (i % 10), 14);
      if (i % 7 === 0) row.Amount = money(amount * 1.1), row["Updated At"] = ts(50 + (i % 5), 15);
    }
    crm.push(row);
  }
  if (batch === "export-2") {
    for (let i = 40; i < 52; i++) {
      crm.push({ "Deal ID": `D-${1000 + i}`, Client: CLIENTS[i % CLIENTS.length], Amount: money(8000 + r() * 40000), Stage: "Open", "Updated At": ts(55, 10) });
    }
    crm.push({ ...crm[1], "Deal ID": "D-BAD", Stage: "Pending" });
    crm.push({ ...crm[0], "Updated At": "2026-01-01T00:00:00Z", Stage: "Open" });
  }
  const adDays = batch === "export-1" ? 40 : 50;
  for (let d = 0; d < adDays; d++) {
    for (let c = 0; c < CLIENTS.length; c++) {
      const cost = Math.round((200 + r() * 1800) * 1_000_000);
      ads.push({ campaign_id: `C-${c}-${d}`, client_name: CLIENTS[c].toUpperCase(), day: `${ts(d, 0).slice(0, 10)}`, cost_micros: cost, updated_at: ts(d, 6) });
    }
  }
  const tsDays = batch === "export-1" ? 40 : 48;
  for (let d = 0; d < tsDays; d++) {
    for (let c = 0; c < CLIENTS.length; c++) {
      const h = Math.round((2 + r() * 14) * 4) / 4;
      timesheets.push({ entry_id: `T-${c}-${d}`, client: ` ${CLIENTS[c]} `, work_date: ts(d, 0).slice(0, 10), hours: String(h), updated_at: ts(d, 18) });
    }
  }
  return { crm, ads, timesheets };
}

export function rawFor(source: SourceId, batch: BatchId) {
  return exportBatch(batch)[source];
}
