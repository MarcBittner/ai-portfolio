async function ask(url: string, body?: unknown): Promise<Response> {
  let reply: Response;
  try {
    reply = await fetch(url, body === undefined ? {} : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new Error("The desk did not answer. Check your connection and press again. Nothing is lost.");
  }
  if (!reply.ok) {
    const got = await reply.json().catch(() => null);
    throw new Error(typeof got?.detail === "string" ? got.detail : "The desk did not answer. Press again. Nothing is lost.");
  }
  return reply;
}

export const post = async <T,>(url: string, body: unknown): Promise<T> => (await ask(url, body)).json();
export const text = async (url: string, body?: unknown): Promise<string> => (await ask(url, body)).text();

export function save(content: string, name: string) {
  const url = URL.createObjectURL(new Blob([content], { type: "text/csv" }));
  const link = Object.assign(document.createElement("a"), { href: url, download: name });
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
