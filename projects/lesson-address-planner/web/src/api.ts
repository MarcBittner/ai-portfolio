export type Ticket = "canonical" | "hreflang" | "sitemap" | "index" | "server";

export interface Setup {
  csv: string;
  share: number;
  default: string;
  main: string[];
  days: Partial<Record<Ticket, number>>;
  shipped: Ticket[];
  broken: boolean;
}

export const SAMPLE: Setup = { csv: "", share: 0.6, default: "en", main: [], days: {}, shipped: [], broken: false };

export interface Totals { search: number; answers: number; untidy: number; bad: number }
export interface Tags { canonical: string; hreflang: Record<string, string> | null; sitemap: boolean }
export interface Lesson { key: string; title: string; addresses: number; languages: number; searches: number; risk: number; bad: number; untidy: number }
export interface Cell {
  url: string; row: string; lang: string; main: string; why: string; say: string; head: string;
  role: "main" | "own" | "copy" | "untranslated";
  look: "good" | "loose" | "bad" | "rest";
  notes: string[] | null;
  own: number;
  now: Tags & { noindex: boolean; blocked: boolean; links: number; searches: number; title: string };
  to: Tags;
  words: [number, number];
}
export interface Step { ticket: Ticket; pages: number; days: number; first: number; after: Totals }
export interface Reply {
  pages: number; versions: number; searches: number; more: number; differ: number; open: string;
  lessons: Lesson[]; today: Totals; now: Totals; stopped: string[]; langs: string[]; rows: string[]; cells: Cell[];
  order: { steps: Step[]; missed: number; cheapest: number };
  missing: { lang: string; lessons: number; searches: number }[];
}

const PATIENCE = 90_000;

async function post(path: string, body: object, signal?: AbortSignal) {
  const stop = new AbortController();
  let late = false;
  const timer = setTimeout(() => { late = true; stop.abort(); }, PATIENCE);
  signal?.addEventListener("abort", () => stop.abort());
  let res: Response;
  try {
    res = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: stop.signal });
  } catch (err) {
    if (signal?.aborted) throw err;
    throw new Error(late ? "The server took too long. Try again, or send one section of the site at a time." : "The server cannot be reached. The page still shows the last answer. Try again in a moment.");
  } finally {
    clearTimeout(timer);
  }
  if (!res.ok) {
    const say = await res.json().then((r) => r.error as string, () => "");
    throw new Error(say || `The server answered ${res.status}. Try again in a moment.`);
  }
  return res;
}

export const plan = async (setup: Setup, lesson: string, signal?: AbortSignal): Promise<Reply> => (await post("/api/plan", { ...setup, lesson }, signal)).json();
export const text = async (setup: Setup, kind: "map" | "sitemap" | "crawl") => (await post("/api/export", { ...setup, kind })).text();
