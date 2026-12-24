import ts from "typescript";
import { describe, expect, it } from "vitest";
import { applyChange, findChanges, stateNames } from "../src/engine/changes.ts";
import { compileSource } from "../src/engine/compile.ts";
import { sample } from "./helpers.ts";

const TEN = `export type Light = "red" | "green" | "off";
export const LIMIT_MS = 2_000;
export function isOld(age: number): boolean { return age >= LIMIT_MS; }
export function same(a: string, b: string): boolean { return a === b; }
export function both(a: boolean, b: boolean): boolean { return a && !b; }
export function area(w: number, h: number): number { return w * h - 1; }
export function label(name: string): string { return "Hello " + name; }
export function turn(light: Light): Light { return light === "red" ? "green" : "red"; }
export function log(sink: { add(text: string): void }): void { sink.add("x"); }
export function first(list: number[]): number | undefined { return list[0]; }
export function count(list: number[]): number { let n = 0; for (const x of list) n += x; return n; }
export const on = (): boolean => true;
`;

const EXPECTED = [
  "2 constant 2_000 -> 20_000", "2 constant 2_000 -> 2_001",
  "3 boundary age >= LIMIT_MS -> age > LIMIT_MS", "3 comparison age >= LIMIT_MS -> age < LIMIT_MS",
  "4 comparison a === b -> a !== b",
  "5 boolean a && !b -> a || !b", "5 boolean !b -> b",
  "6 arithmetic w * h - 1 -> w * h + 1", "6 arithmetic w * h -> w / h", "6 constant 1 -> 10", "6 constant 1 -> 2",
  '8 comparison light === "red" -> light !== "red"', '8 state name "red" -> "green"', '8 state name "green" -> "off"', '8 state name "red" -> "green"',
  '9 early return sink.add("x"); -> return;', '9 removed call sink.add("x") -> (removed)',
  "10 constant 0 -> 1",
  "11 constant 0 -> 1", "11 arithmetic n += x -> n -= x",
  "12 boolean true -> false",
];

const states = stateNames({ "ten.ts": TEN });
const changes = findChanges("ten.ts", TEN, states);

function typeErrors(source: string): string[] {
  const options: ts.CompilerOptions = { strict: true, target: ts.ScriptTarget.ES2022, noEmit: true, lib: ["lib.es2022.d.ts"], types: [] };
  const host = ts.createCompilerHost(options);
  const read = host.getSourceFile;
  host.getSourceFile = (name, target) => (name === "ten.ts" ? ts.createSourceFile(name, source, target) : read(name, target));
  return ts.getPreEmitDiagnostics(ts.createProgram(["ten.ts"], options, host)).map((d) => ts.flattenDiagnosticMessageText(d.messageText, " "));
}

describe("the engine on ten small functions", () => {
  it("makes exactly the expected changes", () => {
    expect(changes.map((c) => `${c.line} ${c.kind} ${c.before} -> ${c.after}`).sort()).toEqual([...EXPECTED].sort());
  });

  it("makes changes that all compile", () => {
    expect(typeErrors(TEN)).toEqual([]);
    for (const change of changes) expect(typeErrors(applyChange(TEN, change)), change.key).toEqual([]);
  }, 60_000);

  it("turns on one change at a time, and nothing else", () => {
    const compiled = compileSource("ten.ts", TEN, states);
    const load = (code: string, on: number) => {
      const exports: Record<string, (...args: unknown[]) => unknown> = {};
      new Function("exports", "require", "$", code)(exports, () => ({}), { m: (n: number) => n === on, s: () => {} });
      return exports;
    };
    const observe = (m: Record<string, (...args: unknown[]) => unknown>) => {
      const calls: string[] = [];
      m.log!({ add: (text: string) => calls.push(text) });
      return JSON.stringify([
        m.LIMIT_MS, [1_999, 2_000, 2_001, 20_001].map((n) => m.isOld!(n)), m.same!("a", "a"), m.same!("a", "b"),
        [[true, true], [true, false], [false, false], [false, true]].map(([a, b]) => m.both!(a, b)), m.area!(3, 4), m.label!("you"),
        ["red", "green", "off"].map((l) => m.turn!(l)), calls, m.first!([7, 8]), m.count!([2, 3]), m.on!(),
      ]);
    };
    const correct = observe(load(compiled.code, -1));
    for (const [n, change] of compiled.changes.entries()) {
      const byHand = compileSource("ten.ts", applyChange(TEN, change), new Map());
      const switched = observe(load(compiled.code, n));
      expect(switched, change.key).toBe(observe(load(byHand.code, -1)));
      expect(switched, change.key).not.toBe(correct);
    }
  });

  it("gives every change of the sample its own key, and code that parses", () => {
    const files = sample();
    const all = Object.entries(files).filter(([path]) => /^src\/.*\.ts$/.test(path) && !path.includes(".test."));
    const names = stateNames(Object.fromEntries(all));
    const keys = all.flatMap(([path, source]) => {
      const found = findChanges(path, source, names);
      for (const change of found) {
        const parsed = ts.createSourceFile(path, applyChange(source, change), ts.ScriptTarget.ES2023) as ts.SourceFile & { parseDiagnostics: unknown[] };
        expect(parsed.parseDiagnostics, change.key).toEqual([]);
      }
      return found.map((change) => change.key);
    });
    expect(new Set(keys).size).toBe(keys.length);
    expect(keys.length).toBeGreaterThan(300);
  });
});
