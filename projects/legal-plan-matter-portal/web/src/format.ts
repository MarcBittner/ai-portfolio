export type Tone = "success" | "warning" | "error" | "info" | "default";

const STATUS_LABELS: Record<string, string> = {
  scheduled: "Scheduled",
  not_eligible: "Not eligible",
  integration_failed: "Integration failed",
  eligibility_passed: "Eligibility passed",
  received: "Received",
};

export function statusLabel(status: string): string {
  return STATUS_LABELS[status] ?? status;
}

export function statusTone(status: string): Tone {
  if (status === "scheduled") return "success";
  if (status === "not_eligible") return "warning";
  if (status === "integration_failed") return "error";
  if (status === "eligibility_passed" || status === "received") return "info";
  return "default";
}

export function money(value: string): string {
  if (!value) return "—";
  const amount = Number(value);
  return Number.isFinite(amount) ? `$${amount.toFixed(2)}` : value;
}

export function shortTime(iso: string): string {
  if (!iso) return "";
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return iso;
  return parsed.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

export function outcomeTone(outcome: string): Tone {
  if (outcome === "ok") return "success";
  if (outcome === "retry") return "warning";
  return "error";
}
