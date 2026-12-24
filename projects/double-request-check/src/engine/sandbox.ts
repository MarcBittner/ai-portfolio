import { newQuickJSWASMModule, type QuickJSContext, type QuickJSDeferredPromise, type QuickJSHandle, type QuickJSRuntime } from "quickjs-emscripten";
import { transform } from "sucrase";
import { InputError } from "./types.js";

let quickjs = await newQuickJSWASMModule();
const CPU_MS = 250;

export type OpKind = "begin" | "query" | "commit" | "rollback" | "outside";
export interface Op {
  kind: OpKind;
  payload: any;
  promise: QuickJSDeferredPromise;
}
export interface HandlerError {
  message: string;
  code?: string;
}

// The names and the shape of the results are those of TypeORM's DataSource and EntityManager.
const PRELUDE = `
const op = async (kind, payload) => JSON.parse(await __op(kind, JSON.stringify(payload ?? null)));
const query = (sql, params) => op("query", { sql, params });
let open = false;
const db = {
  query: (sql, params) => {
    if (open) throw new Error("db.query inside a transaction would use another connection; use tx.query");
    return query(sql, params);
  },
  transaction: async (a, b) => {
    const work = b ?? a, level = b ? a : null;
    if (open) throw new Error("a transaction inside a transaction is not supported");
    open = true;
    try {
      await op("begin", level);
      let result;
      try { result = await work({ query }); await op("commit"); }
      catch (e) { await op("rollback", e?.code ?? null).catch(() => {}); throw e; }
      return result;
    } finally { open = false; }
  },
};
const outside = { call: (name, body) => op("outside", { name, body }) };
globalThis.console = { log() {}, warn() {}, error() {} };
globalThis.__run = (handle, input) => {
  Promise.resolve().then(() => handle(db, JSON.parse(input), outside)).then((v) => __done(JSON.stringify(v ?? null)))
    .catch((e) => __fail(JSON.stringify({ message: String(e?.message ?? e), code: e?.code == null ? undefined : String(e.code) })));
};`;

export function compile(code: string): string {
  if (!code.trim()) throw new InputError("Handler: export one async function, handle(db, input, outside).");
  if (code.length > 20_000) throw new InputError("Handler: longer than 20,000 characters.");
  if (/^\s*import\b/m.test(code) || /\brequire\s*\(/.test(code)) {
    throw new InputError("Handler: import is not available here. Use db, input and outside.");
  }
  try {
    return transform(code, { transforms: ["typescript"], disableESTransforms: true }).code;
  } catch (e) {
    const m = (e as Error).message.match(/^(.*) \((\d+):(\d+)\)$/);
    throw new InputError(m ? `Handler, line ${m[2]}: ${m[1].replace(/^Error transforming.*?: /, "")}` : `Handler: ${(e as Error).message}`);
  }
}

/** One request: a JavaScript engine of its own, which can reach nothing but the three objects above. */
export class HandlerRun {
  readonly queue: Op[] = [];
  result?: { value: any } | { error: HandlerError };
  private runtime: QuickJSRuntime;
  private vm: QuickJSContext;
  private deadline = 0;
  private promises: QuickJSDeferredPromise[] = [];

  constructor(compiled: string, input: unknown) {
    this.runtime = quickjs.newRuntime();
    this.runtime.setMemoryLimit(8 * 1024 * 1024);
    this.runtime.setMaxStackSize(256 * 1024);
    this.runtime.setInterruptHandler(() => Date.now() > this.deadline);
    this.vm = this.runtime.newContext();
    try {
      this.define("__op", (kind, payload) => {
        const promise = this.vm.newPromise();
        this.promises.push(promise);
        this.queue.push({ kind: this.vm.getString(kind) as OpKind, payload: JSON.parse(this.vm.getString(payload)), promise });
        return promise.handle;
      });
      this.define("__done", (v) => { this.result = { value: JSON.parse(this.vm.getString(v)) }; });
      this.define("__fail", (v) => { this.result = { error: JSON.parse(this.vm.getString(v)) }; });
      this.start(compiled, input);
    } catch (e) {
      this.dispose();
      throw e;
    }
  }

  private define(name: string, fn: (...args: QuickJSHandle[]) => QuickJSHandle | void): void {
    this.vm.newFunction(name, fn).consume((f) => this.vm.setProp(this.vm.global, name, f));
  }

  private start(compiled: string, input: unknown): void {
    this.deadline = Date.now() + CPU_MS;
    this.vm.unwrapResult(this.vm.evalCode(PRELUDE, "prelude.js")).dispose();
    const loaded = this.vm.evalCode(compiled, "handler", { type: "module" });
    if (loaded.error) throw this.fault(loaded.error);
    const exports = loaded.value;
    const names: string[] = this.vm.unwrapResult(this.vm.evalCode("(m) => JSON.stringify(Object.keys(m).filter((k) => typeof m[k] === 'function'))"))
      .consume((f) => this.vm.unwrapResult(this.vm.callFunction(f, this.vm.undefined, exports)).consume((s) => JSON.parse(this.vm.getString(s))));
    const name = names.includes("handle") ? "handle" : names.length === 1 ? names[0] : undefined;
    if (!name) {
      exports.dispose();
      throw new InputError("Handler: export one async function, handle(db, input, outside).");
    }
    const handle = this.vm.getProp(exports, name);
    const json = this.vm.newString(JSON.stringify(input ?? null));
    const run = this.vm.getProp(this.vm.global, "__run");
    const called = this.vm.callFunction(run, this.vm.undefined, handle, json);
    [handle, json, run, exports].forEach((h) => h.dispose());
    this.vm.unwrapResult(called).dispose();
    this.turn();
  }

  private fault(error: QuickJSHandle): InputError {
    const e = this.vm.dump(error);
    error.dispose();
    if (/interrupted/.test(e?.message)) return new InputError("Handler: runs too long without touching the database.");
    return new InputError(`Handler: ${e?.name ?? "Error"}: ${e?.message ?? e}`);
  }

  private turn(): void {
    this.deadline = Date.now() + CPU_MS;
    const ran = this.runtime.executePendingJobs();
    if (ran.error) throw this.fault(ran.error);
    if (Date.now() > this.deadline) throw new InputError("Handler: runs too long without touching the database.");
  }

  answer(op: Op, outcome: { value: unknown } | { error: HandlerError }): void {
    if ("value" in outcome) {
      this.vm.newString(JSON.stringify(outcome.value ?? null)).consume((h) => op.promise.resolve(h));
    } else {
      this.vm.newError(outcome.error.message).consume((h) => {
        if (outcome.error.code) this.vm.newString(outcome.error.code).consume((c) => this.vm.setProp(h, "code", c));
        op.promise.reject(h);
      });
    }
    this.turn();
  }

  dispose(): void {
    try {
      for (const p of this.promises) p.dispose();
      this.vm.dispose();
      this.runtime.dispose();
    } catch {
      // QuickJS can abort here after it was interrupted in the middle of a big string. The next requests get a new engine.
      void newQuickJSWASMModule().then((fresh) => { quickjs = fresh; });
    }
  }
}
