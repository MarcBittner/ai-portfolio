export const STATUS: Record<string, string> = {
  posted: "Posted to ERP", held: "Held for a person", waiting_retry: "Waiting for ERP", rejected: "Rejected",
};

export const OUTCOME: Record<string, string> = {
  posted: "Posted. The ERP has the order.",
  held: "Held. Nothing was sent to the ERP until a person decides.",
  waiting_retry: "Saved, but the ERP did not answer. Press Retry when it is back.",
  duplicate: "Duplicate. This message was already processed, so nothing changed.",
  stale: "Old revision. A newer one is already here, so this was ignored.",
  rejected: "Rejected. Nothing was sent to the ERP.",
};

export const money = (n: number) => n.toLocaleString("en-US", { style: "currency", currency: "USD" });

export const used = (committed: number, limit: number) => Math.min(100, Math.round((committed / limit) * 100));
