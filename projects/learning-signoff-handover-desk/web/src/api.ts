export class ApiError extends Error {
  constructor(public lines: string[]) {
    super(lines.join(" "));
  }
}

export async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? undefined : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new ApiError(["The desk did not answer. Your work is still on this page. Try again."]);
  }
  const text = await r.text();
  if (!r.ok) {
    let detail: unknown;
    try { detail = JSON.parse(text).detail; } catch { /* not JSON */ }
    throw new ApiError(Array.isArray(detail) ? detail.map(String) : [typeof detail === "string" ? detail : `Request failed (${r.status})`]);
  }
  return (r.headers.get("content-type")?.includes("json") ? JSON.parse(text) : text) as T;
}

export const messages = (e: unknown) => (e instanceof ApiError ? e.lines : [(e as Error).message]);

export function download(name: string, text: string, type: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
