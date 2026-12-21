import type {
  AssistResult,
  EligibilityResult,
  ElectionResult,
  EnrollmentOverview,
  Matter,
  Meta,
  StandardsResult,
  TraceEvent,
  WebhookResult,
  WebhookRow,
} from "./types";

let visitor = "";
function visitorId(): string {
  if (!visitor) {
    visitor = "portal-" + Math.random().toString(36).slice(2, 10);
  }
  return visitor;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: {
      "content-type": "application/json",
      "x-visitor-id": visitorId(),
      ...(init?.headers ?? {}),
    },
  });
  if (!response.ok) {
    let message = `HTTP ${response.status}`;
    try {
      const body = (await response.json()) as { error?: string; detail?: string };
      if (body && typeof body.error === "string") message = body.error;
    } catch {
      // keep the status line when the body is not JSON
    }
    throw new Error(message);
  }
  return (await response.json()) as T;
}

export const api = {
  meta: () => request<Meta>("/api/v1/meta"),
  enrollment: () => request<EnrollmentOverview>("/api/v1/enrollment"),
  elect: (memberId: string, planCode: string, payrollFault: string) =>
    request<ElectionResult>("/api/v1/enrollment/elect", {
      method: "POST",
      body: JSON.stringify({ member_id: memberId, plan_code: planCode, payroll_fault: payrollFault }),
    }),
  eligibility: (memberId: string, matterType: string) =>
    request<EligibilityResult>(`/api/v1/members/${encodeURIComponent(memberId)}/eligibility`, {
      method: "POST",
      body: JSON.stringify({ matter_type: matterType }),
    }),
  matters: () => request<{ matters: Matter[] }>("/api/v1/matters"),
  createMatter: (payload: { member_id: string; matter_type: string; description: string; provider_fault: string }) =>
    request<{ matter: Matter }>("/api/v1/matters", { method: "POST", body: JSON.stringify(payload) }),
  retryMatter: (code: string, providerFault: string) =>
    request<{ matter: Matter }>(`/api/v1/matters/${encodeURIComponent(code)}/retry`, {
      method: "POST",
      body: JSON.stringify({ provider_fault: providerFault }),
    }),
  events: () => request<{ events: TraceEvent[] }>("/api/v1/integrations/events?limit=40"),
  simulateWebhook: (eventId?: string) =>
    request<WebhookResult>("/api/v1/integrations/employer-feed/simulate", {
      method: "POST",
      body: JSON.stringify(eventId ? { event_id: eventId } : {}),
    }),
  webhooks: () => request<{ webhooks: WebhookRow[] }>("/api/v1/integrations/webhooks"),
  assist: (memberId: string, question: string) =>
    request<AssistResult>("/api/v1/assist/coverage", {
      method: "POST",
      body: JSON.stringify({ member_id: memberId, question }),
    }),
  standards: () => request<StandardsResult>("/api/v1/standards"),
  reset: () => request<{ status: string; message: string }>("/api/v1/demo/reset", { method: "POST", body: "{}" }),
};
