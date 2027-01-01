export type Change = { type: string; [key: string]: unknown };
export type Plan = Record<string, unknown>;
export type Status = 'on track' | 'at risk' | 'likely to miss' | 'stopped';

export interface Bar { step: string; person: string; craft: string; works: boolean; from: number; to: number }
export interface Step { kind: string; owner: string; days: number; choices: string[] }
export interface Item {
  name: string; kind: string; release: number; cost: number; keep: boolean; paused: boolean; ai: boolean;
  ai_state: 'yes' | 'few' | 'none'; chance: number; by_last: number; was: number; status: Status; end: number | null;
  bars: Bar[]; waits: { person: string; days: number }[]; steps: Step[];
}
export interface Person {
  name: string; craft: string; support: number; helps: boolean; away: number; asked: number; has: number;
  waiting: number; items: string[];
}
export interface Look {
  items: Item[]; people: Person[]; busiest: Person | null; loss: number; base_loss: number; total: number;
  freezes: number[]; late_share: number; days: number; replays: number; changes: { change: Change; text: string }[];
}
export interface Move { item: string; from: number; to: number }
export interface Advised { change: Change; text: string; before: number; after: number; up: Move[]; down: Move[] }
export interface AiRow {
  item: string; on: boolean; measured: boolean; saved: number; added: number; checker: string; gain: number;
  up: Move[]; down: Move[];
}
export interface Measure {
  step: string; checking: boolean; hand: number; ai: number; hand_pace: number | null; ai_pace: number | null;
}
export interface Advice {
  advice: { before: number; after: number; steps: Advised[] };
  ai: { rows: AiRow[]; everywhere: number | null; measures: Measure[]; enough: number };
}
export interface Note { lines: string[]; explanation: string; written_by: 'rules' | 'model'; why_rules: string }
export interface Tables { roadmap: string; team: string; history: string }

const wait = (ms: number) => new Promise((done) => setTimeout(done, ms));

/** The server sleeps when nobody looks, so a first request may meet it while it wakes. */
export async function post<T>(path: string, body: unknown): Promise<T> {
  for (let attempt = 0; ; attempt++) {
    let reply: Response | undefined;
    try {
      reply = await fetch(`/api/${path}`, {
        method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body),
        signal: AbortSignal.timeout(60_000),
      });
    } catch {
      if (attempt >= 3) throw new Error('The server did not answer. Check the connection and press again.');
    }
    if (reply && (reply.status < 500 || attempt >= 3)) {
      const answer = await reply.json().catch(() => ({}));
      if (reply.ok) return answer as T;
      throw new Error(answer.error ?? 'The server could not do this. Press again in a moment.');
    }
    await wait(1500);
  }
}
