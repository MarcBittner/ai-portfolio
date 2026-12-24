export async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(`/api/${path}`, body === undefined ? undefined
      : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new Error("The server did not answer. Try again in a moment.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok) {
    const d = data?.detail;
    throw new Error(typeof d === "string" ? d : Array.isArray(d) ? `${d[0]?.loc?.slice(1).join(" ")}: ${d[0]?.msg}` : `Error ${r.status}`);
  }
  return data as T;
}
