async function send(path: string, body?: unknown): Promise<Response> {
  let r: Response;
  try {
    r = await fetch(path, body === undefined ? undefined : {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
      signal: AbortSignal.timeout(90_000),
    });
  } catch (e) {
    if ((e as Error).name === "TimeoutError")
      throw new Error("No answer within 90 seconds. Your work is still on this page. Try again, or use fewer days of log.");
    throw new Error("The server did not answer. Your work is still on this page. Try again.");
  }
  if (!r.ok) {
    const detail = await r.json().then((d) => d.detail).catch(() => null);
    throw new Error(typeof detail === "string" ? detail : `The server answered ${r.status}. Try again.`);
  }
  return r;
}

export const call = async <T>(path: string, body?: unknown): Promise<T> => (await send(path, body)).json();

export async function download(path: string, body: unknown, name: string): Promise<void> {
  const url = URL.createObjectURL(await (await send(path, body)).blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}
