function visitor(): string {
  let name = "";
  try {
    name = localStorage.getItem("visitor") ?? "";
    if (!name) localStorage.setItem("visitor", (name = `Visitor ${100 + Math.floor(Math.random() * 900)}`));
  } catch {
    name = "A visitor";
  }
  return name;
}

export const me = visitor();

async function answer<T>(response: Response): Promise<T> {
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(typeof body.detail === "string" ? body.detail : `The server answered ${response.status}.`);
  return body as T;
}

export const read = <T,>(path: string) => fetch(`/api/${path}`).then((r) => answer<T>(r));
export const send = <T,>(path: string, body: object = {}) =>
  fetch(`/api/${path}`, {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ by: me, ...body }),
  }).then((r) => answer<T>(r));
