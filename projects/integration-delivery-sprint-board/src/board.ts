export const STAGES = ["design", "build", "test", "staging", "deployed"] as const;
export type Stage = (typeof STAGES)[number];
export type Fact = "contract" | "tests" | "alert" | "rollback";
export interface Card { id: string; title: string; team: string; points: number; stage: Stage; contract: boolean; tests: boolean; alert: boolean; rollback: boolean; }

const NEEDS: Partial<Record<Stage, { fact: Fact; reason: string }[]>> = {
  build: [{ fact: "contract", reason: "No agreed interface contract: design is not finished." }],
  staging: [{ fact: "tests", reason: "Automated tests are not passing." }],
  deployed: [
    { fact: "alert", reason: "No monitoring alert defined for this change." },
    { fact: "rollback", reason: "No rollback step written down." },
  ],
};

export const CAPACITY = 28;

export function gateReasons(card: Card, to: Stage): string[] {
  const from = STAGES.indexOf(card.stage);
  const target = STAGES.indexOf(to);
  if (target !== from + 1) return [`Cards move one stage at a time: ${card.stage} -> ${STAGES[from + 1] ?? "nowhere"}.`];
  return (NEEDS[to] ?? []).filter((g) => !card[g.fact]).map((g) => g.reason);
}

export class Board {
  cards: Card[] = [];
  constructor() { this.reset(); }
  reset() {
    const c = (id: string, title: string, team: string, points: number, stage: Stage, f: Partial<Record<Fact, boolean>>): Card =>
      ({ id, title, team, points, stage, contract: false, tests: false, alert: false, rollback: false, ...f });
    this.cards = [
      c("INT-1", "Consent API client in publisher page", "publisher-web", 5, "design", { contract: true }),
      c("INT-2", "Forward consent flag on ad request", "ads-platform", 8, "build", { contract: true }),
      c("INT-3", "Consent column in impression events", "data-pipeline", 5, "test", { contract: true, tests: true }),
      c("INT-4", "Consent lookup rate limit and cache", "identity", 5, "staging", { contract: true, tests: true }),
      c("INT-5", "Dashboard for consent-missing rate", "data-pipeline", 3, "design", {}),
    ];
  }
  summary() {
    const committed = this.cards.reduce((s, c) => s + c.points, 0);
    const done = this.cards.filter((c) => c.stage === "deployed").reduce((s, c) => s + c.points, 0);
    return { capacity: CAPACITY, committed, done, overCapacity: committed > CAPACITY, remaining: committed - done };
  }
  find(id: string) { return this.cards.find((c) => c.id === id); }
  move(id: string, to: string): { ok: boolean; reasons: string[]; card?: Card } {
    const card = this.find(id);
    if (!card) return { ok: false, reasons: ["Unknown card."] };
    if (!(STAGES as readonly string[]).includes(to)) return { ok: false, reasons: ["Unknown stage."] };
    const reasons = gateReasons(card, to as Stage);
    if (reasons.length) return { ok: false, reasons, card };
    card.stage = to as Stage;
    return { ok: true, reasons: [], card };
  }
  set(id: string, fact: string, value: boolean) {
    const card = this.find(id);
    if (!card || !["contract", "tests", "alert", "rollback"].includes(fact)) return undefined;
    card[fact as Fact] = value;
    return card;
  }
}
