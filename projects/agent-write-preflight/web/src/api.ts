let sandbox = sessionStorage.getItem("sandbox") ?? "";

export function useSandbox(id: string) {
  sandbox = id;
  sessionStorage.setItem("sandbox", id);
}

export async function call<T>(path: string, body?: unknown, method = body === undefined ? "GET" : "POST"): Promise<T> {
  const form = body instanceof FormData;
  let r: Response;
  try {
    r = await fetch(path, {
      method,
      headers: { "x-sandbox": sandbox, ...(body && !form ? { "content-type": "application/json" } : {}) },
      body: form ? body : body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error("The app did not answer. Try again in a moment.");
  }
  if (!r.ok) {
    const detail = (await r.json().catch(() => null))?.detail;
    throw new Error(typeof detail === "string" ? detail :
      r.status === 422 ? "That input was not accepted. Check the files and their size." : "That did not work. Try again in a moment.");
  }
  return r.json() as Promise<T>;
}
