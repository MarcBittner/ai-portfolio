import type { AppDispatch } from "./index";
import { createBatcher, streamSSE, StreamError } from "./sse";
import { brief, draft, ledger, practiceLive, ui } from "./slices";
import { api } from "./api";
import type { DraftSentence, ScoreItem } from "../types";

const controllers = new Map<string, AbortController>();

function begin(key: string): AbortController {
  controllers.get(key)?.abort();
  const c = new AbortController();
  controllers.set(key, c);
  return c;
}

export function stopStream(key: "brief" | "draft" | "turn") {
  controllers.get(key)?.abort();
}

function end(key: string, ctl: AbortController) {
  if (controllers.get(key) === ctl) controllers.delete(key);
}

const isAbort = (e: unknown) => e instanceof DOMException && e.name === "AbortError";
const msg = (e: unknown) => (e instanceof StreamError ? e.message : "The connection dropped. Press the button to try again.");

export function runBrief(dealId: string, guardrailDemo: boolean) {
  return async (dispatch: AppDispatch) => {
    const ctl = begin("brief");
    dispatch(brief.actions.started({ dealId, guardrailDemo }));
    const batch = createBatcher((t) => dispatch(brief.actions.appended(t)));
    try {
      await streamSSE(`/api/deals/${dealId}/brief${guardrailDemo ? "?embellish=true" : ""}`, undefined, ctl.signal, (e) => {
        if (e.event === "line") {
          batch.flushNow();
          dispatch(brief.actions.lineStarted({ kind: e.data.kind, cites: e.data.cites }));
        } else if (e.event === "token") batch.push(e.data.t);
        else if (e.event === "done") {
          batch.flushNow();
          dispatch(brief.actions.finished({ removed: e.data.removed }));
        }
      });
      end("brief", ctl);
      dispatch(ledger.actions.streamDone());
    } catch (e) {
      batch.flushNow();
      if (isAbort(e)) dispatch(brief.actions.stopped());
      else dispatch(brief.actions.failed(msg(e)));
    }
  };
}

export function runDraft(assetId: string, dealId: string, embellish: boolean) {
  return async (dispatch: AppDispatch) => {
    const ctl = begin("draft");
    dispatch(draft.actions.started({ assetId, dealId }));
    const batch = createBatcher((t) => dispatch(draft.actions.appended(t)));
    try {
      await streamSSE(`/api/library/${assetId}/draft`, { deal_id: dealId, embellish }, ctl.signal, (e) => {
        if (e.event === "sentence") {
          batch.flushNow();
          dispatch(draft.actions.sentenceStarted(e.data.kind));
        } else if (e.event === "token") batch.push(e.data.t);
        else if (e.event === "done") {
          batch.flushNow();
          dispatch(draft.actions.finished(e.data.sentences as DraftSentence[]));
        }
      });
      end("draft", ctl);
      dispatch(ledger.actions.streamDone());
    } catch (e) {
      batch.flushNow();
      if (isAbort(e)) dispatch(draft.actions.stopped());
      else dispatch(draft.actions.failed(msg(e)));
    }
  };
}

export function runTurn(personaId: string, text: string) {
  return async (dispatch: AppDispatch) => {
    const ctl = begin("turn");
    dispatch(practiceLive.actions.sent({ personaId, seller: text }));
    const batch = createBatcher((t) => dispatch(practiceLive.actions.appended(t)));
    let result: { mood: number; scorecard: ScoreItem[]; buyer: string } | null = null;
    let buyer = "";
    try {
      await streamSSE(`/api/personas/${personaId}/turn`, { text }, ctl.signal, (e) => {
        if (e.event === "token") {
          buyer += e.data.t;
          batch.push(e.data.t);
        } else if (e.event === "done") result = { mood: e.data.mood, scorecard: e.data.scorecard, buyer };
      });
      batch.flushNow();
      end("turn", ctl);
      dispatch(ledger.actions.streamDone());
      if (result) {
        const r = result as { mood: number; scorecard: ScoreItem[]; buyer: string };
        dispatch(
          api.util.updateQueryData("personas", undefined, (d) => {
            const p = d.items.find((x) => x.id === personaId);
            if (!p) return;
            p.turns.push({ seller: text, buyer: r.buyer.trim(), mood: r.mood });
            p.mood = r.mood;
            p.scorecard = r.scorecard;
          }),
        );
      }
      dispatch(practiceLive.actions.cleared());
    } catch (e) {
      batch.flushNow();
      if (isAbort(e)) {
        dispatch(practiceLive.actions.cleared());
        dispatch(api.util.invalidateTags(["Personas"]));
      } else dispatch(practiceLive.actions.failed(msg(e)));
    }
  };
}

export function announce(text: string) {
  return (dispatch: AppDispatch) => dispatch(ui.actions.announce(text));
}
