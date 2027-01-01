// The made-up pages and the recorded answers, and what follows from counting them.
import { readFileSync } from "node:fs";
import { LARGE, SMALL_NEW, SMALL_NOW, mergeTable, releaseCheck, route, scoreReader, type Score, type TestPage } from "./rules.js";

export interface PacketPage extends TestPage { insurer: string; scan: boolean }
export interface Recorded { answer: string; tokensIn: number; tokensOut: number; ms: number }

const read = (file: string) => readFileSync(new URL(`../data/${file}`, import.meta.url), "utf8");

function load() {
  const { packet, tests } = JSON.parse(read("pages.json")) as { packet: PacketPage[]; tests: TestPage[] };
  const recorded: Record<string, { packet: Record<string, Recorded>; tests: Record<string, Recorded>; date: string }> = {};
  const scores: Record<string, Score> = {};
  for (const reader of [LARGE, SMALL_NOW, SMALL_NEW]) {
    const own = JSON.parse(read(`recorded/packet-${reader}.json`));
    recorded[reader] = { packet: own.pages, tests: JSON.parse(read(`recorded/${reader}.json`)).pages, date: own.recorded };
    scores[reader] = scoreReader(tests, recorded[reader].tests);
  }
  const release = releaseCheck(tests, scores[SMALL_NOW], scores[SMALL_NEW], recorded[SMALL_NEW].tests);
  // The values written before the pages were printed, merged by the same rules.
  const rightTable = (reviews: Record<string, number>) => mergeTable(packet.map((p) => ({
    page: p.id, kind: p.kind, insurer: p.insurer, text: p.text,
    reading: {
      valuation_date: p.truth.valued,
      claims: p.truth.claims.map((c) => ({
        claim: c.claim, line: 0, loss_date: c.date, status: c.status as "open", paid: c.paid, expense_paid: null,
        reserve: c.held, incurred: null, recovery: null, unreadable: c.held === null ? ["reserve"] : [],
      })),
    },
  })), reviews);
  return {
    packet, tests, recorded, scores, release, rightTable,
    prompt: (file: string) => read(`prompts/${file}`),
    route: (threshold: number) => route(scores[SMALL_NOW], scores[SMALL_NEW], release, threshold),
  };
}

let cache: ReturnType<typeof load> | undefined;
export const library = () => (cache ??= load());
