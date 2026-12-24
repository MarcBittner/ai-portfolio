export type Group = "BROKEN" | "UPDATE" | "NOW" | "HELD" | "WAITS" | "NOT_NOW";
export interface Piece { sku: string; name: string; size: string; priceCents: number; here: number; promised: number; onTheWay: number; elsewhere: number }
export interface Row { client: { id: number; name: string; spendCents: number }; piece: Piece; group: Group; reason: string; offerId: number | null; arrives: string | null; lastText: string | null }
export interface Desk { now: string; store: string; otherStore: string; order: "ASKED_FIRST" | "BUYS_MOST"; ai: boolean; pieces: Piece[]; rows: Row[]; log: string[]; result: { offers: number; bought: number; boughtCents: number } }
export interface Flag { quote: string; problem: string }
export interface Draft { text: string; writer: string; note: string }
export interface Outcome { ok: boolean; message: string; flags: Flag[]; desk: Desk }

const PIECE = "sku name size priceCents here promised onTheWay elsewhere";
const DESK = `now store otherStore order ai pieces { ${PIECE} } rows { group reason offerId arrives lastText client { id name spendCents } piece { ${PIECE} } } log result { offers bought boughtCents }`;

/** This browser's own desk. Without storage the desk lasts as long as the page. */
const deskId = (() => {
  const made = Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, "0")).join("");
  try {
    const kept = localStorage.getItem("desk");
    if (kept && /^[0-9a-f]{32}$/.test(kept)) return kept;
    localStorage.setItem("desk", made);
  } catch { /* storage is switched off */ }
  return made;
})();

async function ask<T>(query: string, variables: Record<string, unknown> = {}): Promise<T> {
  let answer: { data?: T; errors?: { message: string }[] };
  try {
    const response = await fetch("/graphql", { method: "POST", headers: { "Content-Type": "application/json", "X-Desk": deskId }, body: JSON.stringify({ query, variables }) });
    answer = await response.json() as typeof answer;
  } catch {
    throw new Error("The desk did not answer. Check the connection and try again.");
  }
  if (!answer.data || answer.errors) throw new Error(answer.errors?.[0]?.message ?? "The desk did not answer. Try again.");
  return answer.data;
}

const outcome = `{ ok message flags { quote problem } desk { ${DESK} } }`;
const change = (signature: string, call: string) => async (variables: Record<string, unknown> = {}) =>
  Object.values(await ask<Record<string, Outcome>>(`mutation ${signature} { ${call} ${outcome} }`, variables))[0] as Outcome;

export const loadDesk = async () => (await ask<{ desk: Desk }>(`{ desk { ${DESK} } }`)).desk;
export const loadDraft = async (clientId: number, sku: string, useAi: boolean) =>
  (await ask<{ draft: Draft }>("query ($clientId: Int!, $sku: ID!, $useAi: Boolean!) { draft(clientId: $clientId, sku: $sku, useAi: $useAi) { text writer note } }", { clientId, sku, useAi })).draft;
export const checkText = async (clientId: number, sku: string, text: string) =>
  (await ask<{ check: Flag[] }>("query ($clientId: Int!, $sku: ID!, $text: String!) { check(clientId: $clientId, sku: $sku, text: $text) { quote problem } }", { clientId, sku, text })).check;

export const send = change("($clientId: Int!, $sku: ID!, $text: String!)", "send(clientId: $clientId, sku: $sku, text: $text)");
export const move = change("($offerId: Int!)", "moveFromOtherStore(offerId: $offerId)");
export const reply = change("($offerId: Int!, $answer: Answer!)", "clientReplies(offerId: $offerId, answer: $answer)");
export const reportStock = change("($sourceId: ID!, $sku: ID!, $change: Int!)", "reportStock(sourceId: $sourceId, sku: $sku, change: $change)");
export const nextDay = change("", "nextDay");
export const setOrder = change("($order: Order!)", "setOrder(order: $order)");
export const addRequest = change("($name: String!, $sku: ID!, $askedOn: String!, $textsOk: Boolean!, $spend: Float!)", "addRequest(name: $name, sku: $sku, askedOn: $askedOn, textsOk: $textsOk, spend: $spend)");
export const resetSampleData = change("", "resetSampleData");
