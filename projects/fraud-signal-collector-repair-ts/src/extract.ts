import { parse, select, text } from "./html.ts";
import type { Spec } from "./sources.ts";

export type Row = Record<string, string>;

export function run(page: string, spec: Spec): Row[] {
  if (spec.kind === "json") {
    let data: Record<string, unknown>;
    try {
      data = JSON.parse(page);
    } catch {
      return [];
    }
    const rows = data[spec.row];
    if (!Array.isArray(rows)) return [];
    return rows.map((r: Record<string, unknown>) =>
      Object.fromEntries(
        Object.entries(spec.fields).map(([k, f]) => {
          const v = r[f.sel];
          if (v === undefined || v === null) return [k, ""];
          return [k, f.scale && typeof v === "number" ? String(+(v * f.scale).toFixed(2)) : String(v)];
        }),
      ),
    );
  }
  const root = parse(page);
  return select(root, spec.row).map((row) =>
    Object.fromEntries(
      Object.entries(spec.fields).map(([k, f]) => {
        const el = f.sel === "&" ? row : select(row, f.sel)[0];
        if (!el) return [k, ""];
        const raw = f.attr ? (el.attrs[f.attr] ?? "") : text(el);
        return [k, raw];
      }),
    ),
  );
}
