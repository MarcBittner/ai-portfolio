import { Ask, Dispatch, Extraction } from "./types";
import { extract, missing, questionFor, ModelNote } from "./extract";
import { Breaker, dispatch, eligible } from "./dispatch";

export interface CallRecord {
  callId: string; transcript: string; extraction: Extraction; model?: ModelNote; modelSkipped?: string;
  questions: { field: string; text: string }[]; dispatch?: Dispatch; status: "assigned" | "escalated" | "needs-info";
  escalation?: string;
}

const store = new Map<string, CallRecord>();
export const records = () => [...store.values()];
export const clearStore = () => store.clear();

export async function submitCall(callId: string, transcript: string, down: string[], ai?: Ask): Promise<CallRecord> {
  const prior = store.get(callId);
  if (prior) return prior;
  const { extraction, model, skipped } = await extract(transcript, ai);
  const gaps = missing(extraction);
  const rec: CallRecord = {
    callId, transcript, extraction, model, modelSkipped: skipped, status: "needs-info",
    questions: gaps.map((f) => ({ field: f, text: questionFor(f) })),
  };
  if (extraction.emergency) {
    rec.status = "escalated";
    rec.questions = [];
    rec.escalation = "Possible emergency: a person calls back at once and 911 is offered. No provider is booked automatically.";
  } else if (gaps.length === 0 && extraction.service) {
    const d = dispatch(extraction.service, extraction.needs, 0, (id) => !down.includes(id), new Breaker(), true);
    rec.dispatch = d;
    rec.status = d.outcome;
    if (d.outcome === "escalated") rec.escalation = d.reason;
  }
  store.set(callId, rec);
  return rec;
}

export { eligible };
