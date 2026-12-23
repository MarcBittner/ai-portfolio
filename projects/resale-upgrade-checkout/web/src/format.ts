export const usd = (cents: number) => `$${(cents / 100).toFixed(2)}`;

export const tone = (status: string) =>
  status === "confirmed" || status === "ok" ? "good" : status === "pending" || status === "unknown" ? "wait" : "bad";
