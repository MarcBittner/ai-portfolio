export type Body = { code: string; type: string; name: string; upfitter: string };
export type Truck = {
  chassis: { stock: string; model: string; dealer: string; city: string; gvwrLb: number; cabToAxleIn: number };
  stage: string; bodyCode: string | null; lastSequence: number; reservedBy: string | null; version: number;
};
export type Catalog = { store: string; bodies: Body[]; trucks: Truck[] };
export type Match = {
  stock: string; model: string; dealer: string; city: string; bodyCode: string; body: string; upfitter: string;
  availability: string; payloadLb: number; price: number; version: number;
};
export type SearchResult = { matches: Match[]; misses: { stock: string; model: string; reason: string }[]; cached: boolean };
export type FeedEntry = { eventId: string; stock: string; sequence: number; stage: string; bodyCode: string; outcome: string; detail: string };
export type Review = {
  verdict: string;
  golden: { case: string; expected: boolean; got: boolean; passed: boolean }[];
  flips: { stock: string; body: string; before: boolean; after: boolean; payloadBeforeLb: number; payloadAfterLb: number }[];
};
export type Draft = { text: string; source: string; note: string };

export async function call<T>(path: string, body?: unknown, method = body === undefined ? "GET" : "POST"): Promise<{ status: number; data: T }> {
  const response = await fetch(path, {
    method,
    headers: body === undefined ? undefined : { "content-type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const text = await response.text();
  if (response.status >= 500) throw new Error(`The server answered ${response.status}`);
  return { status: response.status, data: (text ? JSON.parse(text) : null) as T };
}
