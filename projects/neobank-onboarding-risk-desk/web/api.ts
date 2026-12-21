const session = (() => {
  const k = "nb-session";
  let s = sessionStorage.getItem(k);
  if (!s) sessionStorage.setItem(k, (s = Math.random().toString(36).slice(2)));
  return s;
})();

export async function call<T = any>(method: string, path: string, body?: unknown, headers: Record<string, string> = {}): Promise<{ status: number; data: T }> {
  const r = await fetch(path, {
    method,
    headers: { "content-type": "application/json", "x-session": session, ...headers },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  return { status: r.status, data: (await r.json()) as T };
}

export const CURRENCIES = ["USD", "EUR", "MYR", "SGD", "THB"];
export const money = (minor: number) => (minor / 100).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
