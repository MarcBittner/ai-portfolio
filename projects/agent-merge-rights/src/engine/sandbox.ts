import { ASYMMETRIC_MATCHERS_OBJECT, chai, customMatchers, GLOBAL_EXPECT, JestAsymmetricMatchers, JestChaiExpect, JestExtend, setState } from "@vitest/expect";
import { clearAllMocks, fn, resetAllMocks, restoreAllMocks, spyOn } from "@vitest/spy";
import type { Learned, Listed, Module, Reply, Request, Switch, TestId, Tried } from "./types.ts";

chai.use(JestExtend);
chai.use(JestChaiExpect);
chai.use(JestAsymmetricMatchers);
const expect = Object.assign((value: unknown, message?: string) => chai.expect(value, message), chai.expect);
Object.assign(expect, (globalThis as Record<symbol, object>)[ASYMMETRIC_MATCHERS_OBJECT]);
Object.defineProperty(globalThis, GLOBAL_EXPECT, { value: expect, configurable: true });
setState({ assertionCalls: 0 }, expect as never);
const chaiExpect = chai.expect as unknown as { extend(expect: object, matchers: object): void };
Object.assign(expect, { extend: (matchers: object) => chaiExpect.extend(expect, matchers) });
chaiExpect.extend(expect, customMatchers);

type Body = (context: object) => unknown;
interface Group { name: string; parent: Group | null; skip: boolean; only: boolean; before: Body[]; after: Body[]; beforeAll: Body[]; afterAll: Body[] }
interface Case { name: string; group: Group; body: Body; skip: boolean; only: boolean }
interface Seen { reached: Set<string>; lines: Record<string, Set<number>> }
type Factory = (exports: object, require: (name: string) => unknown, module: { exports: object }, $: object) => unknown;

const RealDate = Date;
let clockShift = 0;
globalThis.Date = class extends RealDate {
  constructor(...args: unknown[]) {
    super(...((args.length === 0 ? [RealDate.now() + clockShift] : args) as [number]));
  }
  static override now(): number {
    return RealDate.now() + clockShift;
  }
} as DateConstructor;

const namedGaps = <T extends object>(known: T): T => new Proxy(known, {
  get: (target, name) => (name in target ? target[name as keyof T] : () => {
    throw new Error(`vi.${String(name)} is not in the small engine. Hand the time to the function, or use a Stryker report.`);
  }),
});

const AsyncFunction = (async () => {}).constructor as FunctionConstructor;

function fill(name: string, row: unknown): string {
  const values = Array.isArray(row) ? [...row] : [row];
  const named = name.replace(/\$(\w+)/g, (all, key: string) => (typeof row === "object" && row !== null && key in row ? String((row as Record<string, unknown>)[key]) : all));
  return named.replace(/%[sdifjo]/g, (mark) => (mark === "%s" || mark === "%d" || mark === "%i" ? String(values.shift()) : JSON.stringify(values.shift())));
}

/** Loads the compiled modules fresh for every test, so that one test or change cannot leave anything behind for the next. */
export class Sandbox {
  private modules = new Map<string, { test: boolean; code: string; factory?: Factory }>();
  private external: (name: string) => unknown;

  constructor(modules: Module[], external: (name: string) => unknown) {
    for (const { file, test, code } of modules) this.modules.set(file, { test, code });
    this.external = external;
  }

  private async open(file: string, on: Switch | null, seen: Seen | null): Promise<Case[]> {
    const loaded = new Map<string, { exports: object }>();
    const mocks = new Map<string, unknown>();
    const waiting: Promise<void>[] = [];
    const cases: Case[] = [];
    let group: Group = { name: "", parent: null, skip: false, only: false, before: [], after: [], beforeAll: [], afterAll: [] };

    const define = (flags: { skip?: boolean; only?: boolean }) => (name: string, second: unknown, third?: unknown) => {
      const body = (typeof second === "function" ? second : third) as Body | undefined;
      const parents: string[] = [];
      for (let at: Group | null = group; at?.parent; at = at.parent) parents.unshift(at.name);
      const full = [...parents, name].join(" > ");
      const twins = cases.filter((other) => other.name === full || other.name.startsWith(`${full} #`)).length;
      cases.push({ name: twins ? `${full} #${twins + 1}` : full, group, body: body ?? (() => {}), skip: flags.skip === true || !body, only: flags.only === true });
    };
    const describe = (flags: { skip?: boolean; only?: boolean }) => (name: string, body: () => void) => {
      const outer = group;
      group = { name, parent: outer, skip: outer.skip || flags.skip === true, only: outer.only || flags.only === true, before: [], after: [], beforeAll: [], afterAll: [] };
      body();
      group = outer;
    };
    const each = (make: (name: string, body: Body) => void) => (rows: unknown[]) => (name: string, body: (...args: unknown[]) => unknown) => {
      for (const row of rows) make(fill(name, row), () => (Array.isArray(row) ? body(...row) : body(row)));
    };
    const withForms = (maker: typeof define) => Object.assign(maker({}), {
      skip: maker({ skip: true }), todo: maker({ skip: true }), only: maker({ only: true }), each: each(maker({}) as never),
      skipIf: (skip: unknown) => maker({ skip: Boolean(skip) }), runIf: (run: unknown) => maker({ skip: !run }),
    });

    const resolve = (from: string, name: string): string | null => {
      const parts = from.split("/").slice(0, -1);
      for (const step of name.split("/")) {
        if (step === "..") parts.pop();
        else if (step !== ".") parts.push(step);
      }
      const path = parts.join("/");
      const stem = path.replace(/\.[cm]?jsx?$/, "");
      return [path, `${stem}.ts`, `${stem}.tsx`, `${path}.js`, `${path}/index.ts`, `${path}/index.tsx`].find((candidate) => this.modules.has(candidate)) ?? null;
    };

    const vi = (from: string) => namedGaps({
      fn, spyOn, clearAllMocks, resetAllMocks, restoreAllMocks, mocked: (value: unknown) => value, hoisted: (make: () => unknown) => make(),
      mock: (name: string, make?: (original: () => Promise<unknown>) => unknown) => {
        const path = resolve(from, name) ?? name;
        const original = () => (this.modules.has(path) ? load(path) : this.external(name)) as Record<string, unknown>;
        const made = typeof make === "function" ? make(async () => original()) : Object.fromEntries(Object.entries(original()).map(([key, value]) => [key, typeof value === "function" ? fn() : value]));
        waiting.push(Promise.resolve(made).then((value) => void mocks.set(path, value)));
      },
      mocksReady: () => Promise.all(waiting),
    });
    const vitest = (from: string) => ({
      describe: withForms(describe as never), it: withForms(define), test: withForms(define), expect, vi: vi(from), vitest: vi(from),
      beforeEach: (body: Body) => group.before.push(body), afterEach: (body: Body) => group.after.push(body),
      beforeAll: (body: Body) => group.beforeAll.push(body), afterAll: (body: Body) => group.afterAll.push(body),
    });

    const start = (path: string): { module: { exports: object }; done: unknown } => {
      const known = this.modules.get(path)!;
      known.factory ??= new (known.test ? AsyncFunction : Function)("exports", "require", "module", "$", `${known.code}\n//# sourceURL=${path}`) as Factory;
      const module = { exports: {} };
      loaded.set(path, module);
      const active = on?.file === path ? on.n : -1;
      const reach = seen && ((n: number) => (seen.reached.add(`${path}:${n}`), false));
      const lines = seen && (seen.lines[path] ??= new Set());
      const see = lines && ((line: number) => void lines.add(line));
      const $ = { m: reach ?? ((n: number) => n === active), s: see ?? (() => {}) };
      const require = (name: string): unknown => {
        if (name === "vitest") return vitest(path);
        const target = name.startsWith(".") ? resolve(path, name) : null;
        if (mocks.has(target ?? name)) return mocks.get(target ?? name);
        if (target) return load(target);
        if (name.startsWith(".")) throw new Error(`Cannot find ${name} from ${path}`);
        return this.external(name);
      };
      return { module, done: known.factory(module.exports, require, module, $) };
    };
    const load = (path: string): object => (loaded.get(path) ?? start(path).module).exports;

    await start(file).done;
    const focused = cases.some((one) => one.only || one.group.only);
    return cases.map((one) => ({ ...one, skip: one.skip || one.group.skip || (focused && !one.only && !one.group.only) }));
  }

  async list(): Promise<Listed> {
    const listed: Listed = { tests: [], skipped: [], broken: [] };
    for (const [file, { test }] of this.modules) {
      if (!test) continue;
      try {
        for (const { name, skip } of await this.open(file, null, null)) (skip ? listed.skipped : listed.tests).push({ file, name });
      } catch (error) {
        listed.broken.push({ file, error: messageOf(error) });
      }
    }
    return listed;
  }

  private async one(test: TestId, on: Switch | null, seen: Seen | null): Promise<string | null> {
    try {
      const found = (await this.open(test.file, on, seen)).find((one) => one.name === test.name);
      if (!found) return "The test is not there any more";
      const groups: Group[] = [];
      for (let at: Group | null = found.group; at; at = at.parent) groups.unshift(at);
      for (const group of groups) for (const hook of group.beforeAll) await hook({});
      for (const group of groups) for (const hook of group.before) await hook({});
      try {
        await found.body({ expect });
      } finally {
        for (const group of groups.reverse()) for (const hook of [...group.after, ...group.afterAll]) await hook({});
      }
      return null;
    } catch (error) {
      return messageOf(error);
    } finally {
      restoreAllMocks();
    }
  }

  async learn(test: TestId, shift: number): Promise<Learned> {
    clockShift = shift;
    const seen: Seen = { reached: new Set(), lines: {} };
    const start = performance.now();
    const error = await this.one(test, null, seen);
    const ms = performance.now() - start;
    clockShift = 0;
    return { error, ms, reached: [...seen.reached], lines: Object.fromEntries(Object.entries(seen.lines).map(([file, lines]) => [file, [...lines]])) };
  }

  /** With a change switched on, the first failing test is enough. */
  async try(tests: TestId[], on: Switch | null, started: () => void): Promise<Tried> {
    const results: Tried["results"] = [];
    for (const test of tests) {
      started();
      const start = performance.now();
      const error = await this.one(test, on, null);
      results.push({ test, error, ms: performance.now() - start });
      if (error !== null && on !== null) break;
    }
    return { results };
  }
}

const messageOf = (error: unknown): string => (error instanceof Error ? `${error.name}: ${error.message}` : String(error)).slice(0, 500);

/** The worker's side of the conversation, the same in the browser and in Node. */
export function serve(post: (reply: Reply) => void, external: (name: string) => unknown): (request: Request) => Promise<void> {
  let sandbox = new Sandbox([], external);
  return async (request) => {
    if (request.type === "load") sandbox = new Sandbox(request.modules, external);
    if (request.type === "list") post({ type: "listed", value: await sandbox.list() });
    if (request.type === "learn") {
      post({ type: "started" });
      post({ type: "learned", value: await sandbox.learn(request.test, request.clockShiftMs) });
    }
    if (request.type === "try") post({ type: "tried", value: await sandbox.try(request.tests, request.on, () => post({ type: "started" })) });
  };
}
