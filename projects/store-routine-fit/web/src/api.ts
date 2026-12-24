export class Problem extends Error {
  constructor(public status: number, public lines: string[]) {
    super(lines.join(" "));
  }
}

const pause = (ms: number) => new Promise((r) => setTimeout(r, ms));

export async function call<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  for (let attempt = 0; ; attempt++) {
    let res: Response;
    try {
      res = await fetch(path, body === undefined ? { signal } : {
        method: "POST", signal,
        headers: { "Content-Type": typeof body === "string" ? "text/plain" : "application/json" },
        body: typeof body === "string" ? body : JSON.stringify(body),
      });
    } catch (e) {
      if (signal?.aborted) throw e;
      throw new Problem(0, ["The server did not answer. Your changes are kept in this browser; try again."]);
    }
    if (res.status === 429 && attempt < 8) {
      await pause(1500);
      continue;
    }
    const text = await res.text();
    if (!res.ok) {
      let lines = [`The server answered ${res.status}.`];
      try {
        lines = JSON.parse(text).problems ?? lines;
      } catch { /* not JSON: keep the plain line */ }
      throw new Problem(res.status, lines);
    }
    return (res.headers.get("content-type")?.includes("json") ? JSON.parse(text) : text) as T;
  }
}

export function download(name: string, text: string) {
  const url = URL.createObjectURL(new Blob([text], { type: "text/csv" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
