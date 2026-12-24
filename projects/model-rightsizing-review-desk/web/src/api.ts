import type { Answer, Consequence, Intake, Review } from "./types";

export const NO_ANSWER = "The server did not answer. Your review is safe in this browser. Try again in a moment.";

async function call(path: string, body?: unknown, signal?: AbortSignal): Promise<Response> {
  let r: Response;
  const limit = AbortSignal.timeout(60_000);
  const either = signal ? AbortSignal.any([signal, limit]) : limit;
  try {
    r = await fetch(path, body === undefined ? { signal: either } : {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal: either,
    });
  } catch (e) {
    if ((e as Error).name === "AbortError") throw e;
    throw new Error(NO_ANSWER);
  }
  if (r.ok) return r;
  if (r.status >= 500) throw new Error(NO_ANSWER);
  const detail = await r.json().then((d) => d.detail, () => null);
  throw new Error(typeof detail === "string" ? detail : `The server refused this (${r.status}).`);
}

export const getSample = (): Promise<Review> => call("/api/sample").then((r) => r.json());
export const getPlan = (review: Review, signal?: AbortSignal): Promise<Answer> => call("/api/plan", review, signal).then((r) => r.json());
export const getConsequences = (review: Review, product: string, signal?: AbortSignal): Promise<Consequence[]> =>
  call("/api/consequences", { review, product }, signal).then((r) => r.json());
export const getRecord = (review: Review): Promise<string> => call("/api/record", review).then((r) => r.text());
export const readRequest = (text: string): Promise<Intake> => call("/api/intake", { text }).then((r) => r.json());
