import { reactive } from "vue";
import { ApiError, call, describe } from "./api";
import type {
  AppState,
  AskResult,
  BacktestResult,
  CallResult,
  EvalResult,
  Order,
  PublishBlock,
  Published,
} from "./types";

interface Store {
  data: AppState | null;
  error: string;
  evalInput: string;
  evalOut: EvalResult | null;
  bt: BacktestResult | null;
  btBusy: boolean;
  block: PublishBlock | null;
  published: Published | null;
  call: CallResult | null;
  ask: AskResult | null;
  askText: string;
}

export const S: Store = reactive({
  data: null,
  error: "",
  evalInput: "",
  evalOut: null,
  bt: null,
  btBusy: false,
  block: null,
  published: null,
  call: null,
  ask: null,
  askText: "give gold customers 12% over $500",
});

function fail(e: unknown): void {
  S.error = e instanceof ApiError ? e.message : "Request failed. Is the server running?";
}

export async function load(): Promise<void> {
  S.data = await call<AppState>("GET", "/api/state");
}

export async function boot(): Promise<void> {
  try {
    await load();
    S.evalInput = JSON.stringify(S.data?.sample, null, 2);
    await evaluate();
  } catch (e) {
    fail(e);
  }
}

export async function reset(): Promise<void> {
  S.error = "";
  S.bt = null;
  S.block = null;
  S.published = null;
  S.call = null;
  S.ask = null;
  try {
    await call("POST", "/api/reset");
    await boot();
  } catch (e) {
    fail(e);
  }
}

export async function evaluate(): Promise<void> {
  S.error = "";
  let input: unknown;
  try {
    input = JSON.parse(S.evalInput);
  } catch {
    S.error = "The input is not valid JSON.";
    return;
  }
  try {
    S.evalOut = await call<EvalResult>("POST", "/api/evaluate", { input });
  } catch (e) {
    S.evalOut = null;
    fail(e);
  }
}

export function setSample(order: Order): void {
  S.evalInput = JSON.stringify(order, null, 2);
}

export async function editRow(id: string, patch: Record<string, unknown>): Promise<void> {
  S.error = "";
  try {
    await call("PUT", `/api/draft/rows/${id}`, patch);
    S.bt = null;
    S.block = null;
    await load();
    await evaluate();
  } catch (e) {
    fail(e);
    await load();
  }
}

export async function backtest(): Promise<void> {
  if (!S.data) return;
  S.error = "";
  S.btBusy = true;
  try {
    S.bt = await call<BacktestResult>("POST", "/api/backtest", {
      base: S.data.live,
      candidate: S.data.draft,
    });
  } catch (e) {
    fail(e);
  } finally {
    S.btBusy = false;
  }
}

export async function acceptCurrent(caseId: string): Promise<void> {
  try {
    await call("POST", `/api/cases/${caseId}/accept-current`);
    S.block = null;
    await load();
  } catch (e) {
    fail(e);
  }
}

export async function publish(): Promise<void> {
  S.error = "";
  S.published = null;
  S.call = null;
  try {
    S.published = await call<Published>("POST", "/api/publish");
    S.block = null;
    S.bt = null;
    await load();
  } catch (e) {
    if (e instanceof ApiError && e.status === 409 && e.detail && typeof e.detail === "object") {
      const d = e.detail as { message?: string; failing?: PublishBlock["failing"] };
      S.block = { message: describe(d), failing: d.failing ?? [] };
      await load();
    } else {
      fail(e);
    }
  }
}

export async function callEndpoint(version: number, order: Order): Promise<void> {
  try {
    S.call = await call<CallResult>("POST", `/decisions/discounts/v${version}`, order);
  } catch (e) {
    fail(e);
  }
}

export async function proposeRow(useModel: boolean): Promise<void> {
  S.error = "";
  try {
    S.ask = await call<AskResult>("POST", "/api/ask", { text: S.askText, use_model: useModel });
  } catch (e) {
    S.ask = null;
    fail(e);
  }
}

export async function acceptProposal(): Promise<void> {
  if (!S.ask?.proposal) return;
  try {
    await call("POST", "/api/ask/accept", { proposal: S.ask.proposal });
    S.ask = null;
    S.bt = null;
    S.block = null;
    await load();
  } catch (e) {
    fail(e);
  }
}
