import useSWR from "swr";
import type { Conflict, Edit } from "../shared/edits";
import type { Fact, State } from "../shared/model";

export interface Where {
  sid: string;
  partner: string;
}
interface Problem {
  error: string;
  message: string;
  state?: State;
  conflicts?: Conflict[];
  changes?: string[];
}
export class ApiError extends Error {
  constructor(readonly problem: Problem) {
    super(problem.message);
  }
}

const copyKey = (w: Where) => `application:${w.sid}:${w.partner}`;
const readCopy = (w: Where): State | null => {
  try {
    return JSON.parse(localStorage.getItem(copyKey(w)) ?? "null");
  } catch {
    return null;
  }
};
const keepCopy = (w: Where, s: State) => {
  try {
    if ((readCopy(w)?.rev ?? 0) <= s.rev) localStorage.setItem(copyKey(w), JSON.stringify(s));
  } catch {
    // Storage can be full or blocked; the server still has the application.
  }
};

async function send(w: Where, method: string, path: string, body?: object): Promise<State> {
  let r: Response;
  let data: unknown;
  try {
    r = await fetch(`/api/applications/${w.sid}/${w.partner}${path}`, { method, headers: { "Content-Type": "application/json" }, body: body && JSON.stringify(body) });
    data = await r.json();
  } catch {
    throw new ApiError({ error: "offline", message: "The server did not answer. Your work is kept in this browser. Try again in a moment." });
  }
  if (!r.ok) {
    const problem = data as Problem;
    if (problem.state) keepCopy(w, problem.state);
    throw new ApiError(problem);
  }
  keepCopy(w, data as State);
  return data as State;
}

/**
 * Opens the application, handing over this browser's copy in case the server restarted.
 * A signing link must not start a new one: the signer would sign a fresh sample.
 */
async function open(w: Where, create: boolean): Promise<State> {
  const state = readCopy(w);
  if (!state && !create) return send(w, "GET", "");
  try {
    return await send(w, "PUT", "", { state });
  } catch (e) {
    if (!state || !(e instanceof ApiError) || e.problem.error === "offline") throw e;
    localStorage.removeItem(copyKey(w));
    return open(w, create);
  }
}

export async function act(w: Where, path: string, body: object = {}): Promise<State> {
  try {
    return await send(w, "POST", path, body);
  } catch (e) {
    if (!(e instanceof ApiError) || e.problem.error !== "unknown-session") throw e;
    await open(w, path === "/reset");
    return send(w, "POST", path, body);
  }
}

export const saveEdit = (w: Where, edit: Edit, by?: string) => act(w, "/edit", { edit, by });
export const sign = (w: Where, taskId: string, seen: Fact[]) => act(w, "/sign", { taskId, seen });

export function useApplication(w: Where, create = true) {
  const { data, error, mutate } = useSWR<State, ApiError>([w.sid, w.partner], () => open(w, create), { shouldRetryOnError: true, errorRetryInterval: 4000, revalidateOnFocus: true });
  const show = (s: State) => void mutate(s, { revalidate: false });
  /** Runs an action, shows whatever state came back, and passes a refusal on. */
  const run = async (work: Promise<State>): Promise<State> => {
    try {
      const s = await work;
      show(s);
      return s;
    } catch (e) {
      if (e instanceof ApiError && e.problem.state) show(e.problem.state);
      throw e;
    }
  };
  return { state: data, error, run };
}

export function ownSession(): string {
  try {
    const known = localStorage.getItem("session");
    if (known) return known;
  } catch {
    // Storage is blocked: the session lasts as long as this page.
  }
  const made = [...crypto.getRandomValues(new Uint8Array(16))].map((b) => b.toString(16).padStart(2, "0")).join("");
  try {
    localStorage.setItem("session", made);
  } catch {
    // As above.
  }
  return made;
}
