export type RoleId = "member" | "partner" | "staff";

export interface ThemeTokens {
  primary: string;
  secondary: string;
  background: string;
  radius: number;
  font: "sans" | "serif";
  density: "comfortable" | "compact";
}

export interface Tenant {
  name: string;
  theme: ThemeTokens;
}

export interface Directory {
  tenants: Record<string, Tenant>;
  roles: Record<RoleId, string>;
}

export type Field = { name: string; label: string; optional?: boolean } & (
  | { type: "choice"; options: Record<string, string> }
  | { type: "integer"; min: number; max: number }
  | { type: "text"; max: number }
);

export interface Interaction {
  id: string;
  title: string;
  kind: "immediate" | "review";
  fields: Field[];
}

export interface Outcome {
  status: "done" | "pending";
  message: string;
  request_id?: string;
}

export interface RequestView {
  id: string;
  status: "pending" | "approved" | "declined";
  medicine: string;
  member: string;
  events: { at: string; text: string }[];
  reason?: string;
  note?: string;
  decision_note?: string;
  filed_by?: string;
}

export class ApiError extends Error {
  constructor(message: string, readonly field: string | null) {
    super(message);
  }
}

function sessionId(): string {
  const key = "request-console-session";
  let id = sessionStorage.getItem(key);
  if (!id) {
    id = Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16)).join("-");
    id = id.slice(0, 40);
    sessionStorage.setItem(key, id);
  }
  return id;
}

export async function api<T>(path: string, role?: RoleId, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`/api/${path}`, {
      method: body === undefined ? "GET" : "POST",
      headers: {
        "x-session": sessionId(),
        ...(role ? { "x-role": role } : {}),
        ...(body === undefined ? {} : { "content-type": "application/json" }),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError("The server could not be reached. Try again.", null);
  }
  const data = await res.json().catch(() => null);
  if (!res.ok || data === null) {
    throw new ApiError(data?.error?.message ?? "Something went wrong.", data?.error?.field ?? null);
  }
  return data as T;
}
