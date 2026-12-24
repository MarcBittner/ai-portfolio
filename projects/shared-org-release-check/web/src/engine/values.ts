import type { Fields, Value } from './types';

/** Salesforce field names are not case-sensitive. */
export function keyOf(record: Fields, field: string): string {
  const lower = field.toLowerCase();
  return Object.keys(record).find((k) => k.toLowerCase() === lower) ?? field;
}

export const get = (record: Fields, field: string): Value => record[keyOf(record, field)] ?? null;

export const isBlank = (v: Value) => v === null || v === '';

export const same = (a: Value, b: Value) => (isBlank(a) && isBlank(b)) || String(a) === String(b);

export interface Context {
  record: Fields;
  before: Fields | null;
  user: { profile: string; permissions: string[] };
}
