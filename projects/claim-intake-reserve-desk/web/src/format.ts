export const money = (cents: number) =>
  (cents / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });

export const statusLabel = (status: string) =>
  ({ received: "Waiting", opened: "Claim opened", held: "Needs a person", issued: "Issued", pending_approval: "Awaiting approval" })[status] ?? status;
