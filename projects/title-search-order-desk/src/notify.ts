export type Channel = "email" | "sms" | "webhook" | "in-app";

export type NoticeKind = "opened" | "needs-examiner" | "vendor-late" | "delivered" | "rolled-back" | "cancelled";

const ROUTES: Record<NoticeKind, Channel[]> = {
  opened: ["in-app", "webhook"],
  "needs-examiner": ["in-app", "email"],
  "vendor-late": ["in-app", "sms"],
  delivered: ["email", "webhook", "in-app"],
  "rolled-back": ["email", "sms", "in-app"],
  cancelled: ["email", "in-app"],
};

/** The simulated SMS gateway refuses numbers it cannot reach, so those notices fall back to email. */
export function plan(kind: NoticeKind, smsReachable: boolean): { channel: Channel; status: "sent" | "failed" }[] {
  const out: { channel: Channel; status: "sent" | "failed" }[] = ROUTES[kind].map((channel) => ({
    channel,
    status: channel === "sms" && !smsReachable ? "failed" : "sent",
  }));
  if (out.some((o) => o.status === "failed") && !out.some((o) => o.channel === "email")) {
    out.push({ channel: "email", status: "sent" });
  }
  return out;
}
