export type Issue = { path: string; code: string; message: string };
export type Result<T> = { ok: true; value: T } | { ok: false; issues: Issue[] };
export type Check<T> = (input: unknown, path: string) => Result<T>;

export const ok = <T>(value: T): Result<T> => ({ ok: true, value });
export const fail = (path: string, code: string, message: string): Result<never> => ({ ok: false, issues: [{ path, code, message }] });

export const str = (min = 1, max = 120): Check<string> => (v, p) =>
  typeof v !== "string" ? fail(p, "type", "expected a string")
  : v.trim().length < min ? fail(p, "too_short", `needs at least ${min} character(s)`)
  : v.length > max ? fail(p, "too_long", `at most ${max} characters`)
  : ok(v);

export const int = (min: number, max: number): Check<number> => (v, p) =>
  typeof v !== "number" || !Number.isInteger(v) ? fail(p, "type", "expected a whole number")
  : v < min || v > max ? fail(p, "range", `must be between ${min} and ${max}`)
  : ok(v);

export const oneOf = <T extends string>(...values: T[]): Check<T> => (v, p) =>
  typeof v === "string" && (values as string[]).includes(v) ? ok(v as T) : fail(p, "enum", `must be one of ${values.join(", ")}`);

export const bool: Check<boolean> = (v, p) => (typeof v === "boolean" ? ok(v) : fail(p, "type", "expected true or false"));

export const isoDate: Check<string> = (v, p) =>
  typeof v === "string" && /^\d{4}-\d{2}-\d{2}$/.test(v) && !Number.isNaN(Date.parse(v)) ? ok(v) : fail(p, "date", "expected YYYY-MM-DD");

export type Shape = Record<string, Check<unknown>>;
export type Infer<S extends Shape> = { [K in keyof S]: S[K] extends Check<infer T> ? T : never };

export function object<S extends Shape>(shape: S): Check<Infer<S>> {
  return (v, p) => {
    if (typeof v !== "object" || v === null || Array.isArray(v)) return fail(p, "type", "expected an object");
    const issues: Issue[] = [];
    const out: Record<string, unknown> = {};
    for (const [k, check] of Object.entries(shape)) {
      const r = check((v as Record<string, unknown>)[k], `${p}.${k}`);
      if (r.ok) out[k] = r.value;
      else issues.push(...r.issues);
    }
    for (const k of Object.keys(v)) if (!(k in shape)) issues.push({ path: `${p}.${k}`, code: "unknown_prop", message: "not a prop of this block" });
    return issues.length ? { ok: false, issues } : ok(out as Infer<S>);
  };
}
