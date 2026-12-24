import type { DeskState, Traffic } from "../shared/types";

export type Answer = DeskState & { page: { html: string; files: number; bytes: number }; traffic?: Traffic };

function id(): string {
  try {
    const was = localStorage.getItem("desk");
    if (was && /^[0-9a-f-]{36}$/.test(was)) return was;
  } catch {
    // Private mode: the desk lasts as long as this tab.
  }
  const b = crypto.getRandomValues(new Uint8Array(16));
  b[6] = (b[6]! & 0x0f) | 0x40;
  b[8] = (b[8]! & 0x3f) | 0x80;
  const h = [...b].map((x) => x.toString(16).padStart(2, "0")).join("");
  const made = `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
  try {
    localStorage.setItem("desk", made);
  } catch {
    // As above.
  }
  return made;
}
const desk = id();

export async function call(path: string, body?: unknown): Promise<Answer> {
  let r: Response;
  try {
    r = await fetch(`/api/${path}`, {
      method: path === "desk" ? "GET" : "POST", headers: { "x-desk": desk, "content-type": "application/json" },
      body: path === "desk" ? undefined : JSON.stringify(body ?? {}), signal: AbortSignal.timeout(30_000),
    });
  } catch {
    throw new Error("The server did not answer. Try again in a moment.");
  }
  const d = (await r.json().catch(() => null)) as (Answer & { detail?: string }) | null;
  if (!r.ok || !d) throw new Error(d?.detail ?? "The server could not do this. Try again.");
  return d;
}
