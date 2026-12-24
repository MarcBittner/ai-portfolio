export interface Fact {
  label: string;
  value: string;
  heardAt: number;
}

export const FACT_LIFETIME_MS = 900_000;
export const WHISPER_LIMIT_MS = 12_000;
export const BRIDGE_TIMEOUT_MS = 5_000;
export const MS_PER_WORD = 400;
export const MAX_FACTS = 4;

export function freshFacts(facts: Fact[], now: number): Fact[] {
  return facts.filter((fact) => fact.value !== "" && now - fact.heardAt < FACT_LIFETIME_MS).slice(0, MAX_FACTS);
}

export function speakingTime(text: string): number {
  return text.split(" ").length * MS_PER_WORD;
}

/** What the desk hears before the caller is put through. */
export function whisper(reason: string, facts: Fact[], now: number): string {
  let text = `Caller asks about ${reason}.`;
  for (const fact of freshFacts(facts, now)) {
    const longer = `${text} ${fact.label}: ${fact.value}.`;
    if (speakingTime(longer) > WHISPER_LIMIT_MS) return text;
    text = longer;
  }
  return text;
}

export type BridgeState = "joining" | "joined" | "broken";

export interface Bridge {
  callerIn: boolean;
  deskIn: boolean;
  openedAt: number;
}

export function bridgeState(bridge: Bridge, now: number): BridgeState {
  if (bridge.callerIn && bridge.deskIn) return "joined";
  if (now - bridge.openedAt >= BRIDGE_TIMEOUT_MS) return "broken";
  return "joining";
}
