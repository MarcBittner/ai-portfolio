import { readFileSync } from "node:fs";
import { join } from "node:path";
import { Ajv2020, type ValidateFunction } from "ajv/dist/2020.js";
import { ROOT } from "./paths.js";

/** The same schema file the calculator checks against, see src/switchcheck/exchange.py. */
const ajv = new Ajv2020({ allowUnionTypes: true });
ajv.addSchema(JSON.parse(readFileSync(join(ROOT, "schema/exchange.schema.json"), "utf8")) as object, "exchange");
const known = new Map<string, ValidateFunction>();

export class DoesNotFit extends Error {}

export function check<T>(name: string, data: unknown): T {
  let fits = known.get(name);
  if (!fits) known.set(name, (fits = ajv.compile({ $ref: `exchange#/$defs/${name}` })));
  if (!fits(data)) {
    const e = fits.errors?.[0];
    throw new DoesNotFit(`${name}${e?.instancePath.replaceAll("/", ".") ?? ""}: ${e?.message ?? "does not fit"}`);
  }
  return data as T;
}

export interface DefinitionChoice { base: string; edit: { kind: string; months: number; min_history_days: number } | null }
export interface LenderRule { min_income: string; max_days_below_zero: number }
export type Value = { kind: "number"; value: string } | { kind: "none"; code: string; sent_as: number; reason: string };
export interface ResultSide {
  values: Record<string, Value>; answer: "yes" | "no" | "none"; reasons: string[];
  pay_patterns: { text: string; pattern: string; deposits: number; why: string }[]; not_proven: number;
  counts: { used: number; joined: number; dropped: number; not_understood: number }; problems: string[];
  raw_hash: string; rules_hash: string; definition_version: string; definition_hash: string;
}
export interface Explanation { kind: "shares" | "vanishes" | "together"; shares: { cause: string; share: string }[]; causes: string[] }
export interface Result {
  person: string; mode: "suppliers" | "definitions"; left: ResultSide; right: ResultSide; changed: "same" | "numbers" | "answer" | "reason";
  moved: string[]; causes: Record<string, string[]>; answer_causes: string[]; explain: Record<string, Explanation> | null;
}
export interface RowSide { ref: number; account: string; date: string; cents: number; direction: "in" | "out"; text: string; use: string }
export interface Detail {
  explain: Record<string, Explanation>; rows: { left: RowSide | null; right: RowSide | null; moves: Record<string, string[]> }[]; rows_left_out: number;
}
export interface Description {
  definitions: Record<string, { version: string; note: string; hash: string; main: { kind: string; months: number; min_history_days: number };
    attributes: Record<string, { label: string; template: string; unit: string; window: string | null }> }>;
  causes: Record<string, { text: string; rule: string | null }>;
}
export interface Reply { id: number; ok: boolean; error?: string; micros?: number; result?: Result; result_hash?: string; detail?: Detail; description?: Description }
