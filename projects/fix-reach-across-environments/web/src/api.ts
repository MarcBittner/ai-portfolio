export type Open = { id: string; package: string; installed: string; fixed: string; severity: string };
export type Cell = {
  state: "clean" | "exposed" | "unproven" | "absent";
  digests: string[];
  git: string;
  why?: string;
  open: Open[];
};
export type Service = {
  name: string;
  code: string;
  why: string;
  fix: string;
  cells: Record<string, Cell>;
  evidence: string[];
};
export type Report = {
  environments: string[];
  headline: { env: string; exposed: number; unproven: number; total: number; oldest_days: number | null; today: string };
  services: Service[];
  advisories: { id: string; package: string; fixed: string; severity: string; published: string }[];
};
export type Step = {
  kind: "base" | "pr" | "build" | "promote" | "nochange" | "refused" | "cannot";
  service: string;
  title: string;
  env?: string;
  diff?: string;
};
export type Files = Record<string, string>;
export type Result = { files: Files; steps: Step[]; report: Report };

export class ApiError extends Error {
  constructor(
    message: string,
    public file?: string,
  ) {
    super(message);
  }
}

export async function call<T>(path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(
      path,
      body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {},
    );
  } catch {
    throw new ApiError("The server did not answer. Nothing was changed. Wait a moment, then press the button again.");
  }
  const data = await response.json().catch(() => null);
  if (!response.ok || !data) throw new ApiError(data?.message ?? `The server answered ${response.status}.`, data?.file);
  return data as T;
}
