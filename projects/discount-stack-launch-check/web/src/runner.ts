import variant from "@jitl/quickjs-singlefile-browser-release-sync";
import { newQuickJSWASMModuleFromVariant, type QuickJSRuntime, type QuickJSWASMModule } from "quickjs-emscripten-core";
import { functionInput } from "./input";
import type { Answer, Cart, Operation, Settings } from "./types";

export const EXPORT = "cartLinesDiscountsGenerateRun";
/** QuickJS asks after every few thousand steps whether to go on. This many questions is far beyond a normal cart. */
const MAX_TICKS = 2000;
const TOO_LONG = "The function ran too long and was stopped.";
const STUCK = "Not run, because the function got stuck on three carts before this one.";
const MEMORY = 16 * 1024 * 1024;

let engine: Promise<QuickJSWASMModule> | undefined;

function explain(error: unknown): string {
  const e = error as { name?: string; message?: string; stack?: string };
  if (e?.message === "interrupted") return TOO_LONG;
  const line = /run\.js:(\d+)/.exec(e?.stack ?? "")?.[1];
  return `${e?.name ?? "Error"}: ${e?.message || "the function threw something that is not an error"}${line ? ` (line ${line})` : ""}`;
}

function runOne(runtime: QuickJSRuntime, code: string, input: string, cart: Cart): Answer {
  let ticks = 0;
  runtime.setInterruptHandler(() => ++ticks > MAX_TICKS);
  const ctx = runtime.newContext();
  try {
    const loaded = ctx.evalCode(code, "run.js", { type: "module" });
    if (loaded.error) return { ok: false, error: explain(loaded.error.consume((h) => ctx.dump(h))) };
    const module = loaded.value;
    const fn = ctx.getProp(module, EXPORT);
    try {
      if (ctx.typeof(fn) !== "function") return { ok: false, error: `The code has to export a function called ${EXPORT}.` };
      const json = ctx.getProp(ctx.global, "JSON");
      const parse = ctx.getProp(json, "parse");
      const stringify = ctx.getProp(json, "stringify");
      const text = ctx.newString(input);
      const arg = ctx.unwrapResult(ctx.callFunction(parse, ctx.undefined, text));
      try {
        const result = ctx.callFunction(fn, ctx.undefined, arg);
        if (result.error) return { ok: false, error: explain(result.error.consume((h) => ctx.dump(h))) };
        const out = ctx.callFunction(stringify, ctx.undefined, result.value);
        result.value.dispose();
        if (out.error) return { ok: false, error: explain(out.error.consume((h) => ctx.dump(h))) };
        const answer = out.value.consume((h) => ctx.dump(h)) as string | undefined;
        return validate(answer === undefined ? null : JSON.parse(answer), cart);
      } finally {
        for (const h of [arg, text, stringify, parse, json]) h.dispose();
      }
    } finally {
      fn.dispose();
      module.dispose();
    }
  } finally {
    ctx.dispose();
  }
}

/** Runs the code once for each cart, each time in a new context, so nothing carries over from one buyer to the next. */
export async function runAll(code: string, carts: Cart[], s: Settings): Promise<Answer[]> {
  engine ??= newQuickJSWASMModuleFromVariant(variant);
  const quickjs = await engine;
  const open = () => {
    const r = quickjs.newRuntime();
    r.setMemoryLimit(MEMORY);
    r.setMaxStackSize(256 * 1024);
    return r;
  };
  let runtime = open();
  const known = new Map<string, Answer>();
  // Three carts that each run out of steps, memory or a second of time are proof enough.
  let slow = 0;
  try {
    return carts.map((cart) => {
      const input = JSON.stringify(functionInput(cart, s));
      let answer = known.get(input);
      if (!answer) {
        if (slow >= 3) return { ok: false, error: STUCK };
        const start = performance.now();
        try {
          answer = runOne(runtime, code, input, cart);
        } catch (e) {
          // Out of memory can leave the runtime unusable, so the next cart gets a new one.
          answer = { ok: false, error: `The function used up its ${MEMORY / 1024 / 1024} MB of memory or broke the engine (${(e as Error).message?.slice(0, 80)}).` };
          runtime = open();
        }
        if (!answer.ok && (answer.error === TOO_LONG || performance.now() - start > 1000)) slow++;
        known.set(input, answer);
      }
      return answer;
    });
  } finally {
    try {
      runtime.dispose();
    } catch {
      engine = undefined;
    }
  }
}

const isObject = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null && !Array.isArray(v);

/** Checks the answer the way the platform would before it uses it. */
export function validate(output: unknown, cart: Cart): Answer {
  const bad = (error: string): Answer => ({ ok: false, error });
  if (!isObject(output) || !Array.isArray(output.operations)) return bad('The function has to return an object with "operations".');
  const ids = new Set(cart.lines.map((l) => l.id));
  for (const op of output.operations) {
    const kind = isObject(op) ? (["productDiscountsAdd", "orderDiscountsAdd"] as const).find((k) => k in op) : undefined;
    if (!kind) return bad("An operation is neither productDiscountsAdd nor orderDiscountsAdd.");
    const body = (op as Record<string, unknown>)[kind];
    const strategies = kind === "productDiscountsAdd" ? ["ALL", "FIRST", "MAXIMUM"] : ["FIRST", "MAXIMUM"];
    if (!isObject(body) || !strategies.includes(body.selectionStrategy as string)) return bad(`${kind} needs a selectionStrategy: ${strategies.join(", ")}.`);
    if (!Array.isArray(body.candidates)) return bad(`${kind} needs a list of candidates.`);
    for (const c of body.candidates) {
      if (!isObject(c) || !Array.isArray(c.targets) || !c.targets.length) return bad("A candidate has no targets.");
      const v = isObject(c.value) ? c.value : {};
      const pct = isObject(v.percentage) ? Number(v.percentage.value) : undefined;
      const fixed = isObject(v.fixedAmount) ? Number(v.fixedAmount.amount) : undefined;
      if ((pct === undefined) === (fixed === undefined)) return bad("A candidate needs a percentage or a fixedAmount as its value.");
      if (pct !== undefined && !(pct >= 0 && pct <= 100)) return bad(`A percentage of ${pct} is not between 0 and 100.`);
      if (fixed !== undefined && !(fixed >= 0 && fixed < 1e9)) return bad("A fixed amount has to be zero or more.");
      for (const t of c.targets) {
        if (kind === "orderDiscountsAdd") {
          if (!isObject(t) || !isObject(t.orderSubtotal) || !Array.isArray(t.orderSubtotal.excludedCartLineIds)) return bad("An order discount needs an orderSubtotal target with excludedCartLineIds.");
          continue;
        }
        const line = isObject(t) && isObject(t.cartLine) ? t.cartLine : undefined;
        if (!line || !ids.has(line.id as string)) return bad("A target names a cart line that is not in the cart.");
        if (line.quantity != null && !(Number.isInteger(line.quantity) && (line.quantity as number) > 0)) return bad("A target quantity has to be a whole number above zero.");
      }
    }
  }
  return { ok: true, operations: output.operations as Operation[] };
}
