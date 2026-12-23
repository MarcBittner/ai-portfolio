import type { Status } from "./api";

export const STAGES: Record<Status, string> = {
  prequalified: "Prequalified", documents: "Waiting on documents", funded: "Funded", declined: "Declined",
};

export const money = (cents: number) =>
  (cents / 100).toLocaleString("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });

export const newKey = () =>
  `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12).padEnd(10, "0")}`;

export function tally(replies: { created?: boolean; funded_now?: boolean }[], field: "created" | "funded_now") {
  return replies.filter((reply) => reply[field]).length;
}
