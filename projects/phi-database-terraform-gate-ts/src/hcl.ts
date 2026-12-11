import { Attrs, Plan, deepEqual } from "./types";

function value(v: unknown): string {
  if (typeof v === "string" && v.startsWith("aws_")) return v;
  if (Array.isArray(v)) return "[" + v.map(value).join(", ") + "]";
  return JSON.stringify(v);
}

const skip = (v: unknown): boolean => v == null || (Array.isArray(v) && v.length === 0);

export function block(rtype: string, name: string, attrs: Attrs): string[] {
  const lines = [`resource "${rtype}" "${name}" {`];
  for (const [k, v] of Object.entries(attrs)) {
    if (skip(v)) continue;
    if (k === "ingress" || k === "parameter") {
      for (const item of v as Attrs[]) {
        lines.push(`  ${k} {`);
        for (const [ik, iv] of Object.entries(item)) if (!skip(iv)) lines.push(`    ${ik} = ${value(iv)}`);
        lines.push("  }");
      }
    } else if (k === "tags") {
      lines.push("  tags = { " + Object.entries(v as Attrs).map(([tk, tv]) => `${tk} = ${JSON.stringify(tv)}`).join(", ") + " }");
    } else {
      lines.push(`  ${k} = ${value(v)}`);
    }
  }
  return [...lines, "}"];
}

function lineDiff(a: string[], b: string[]): string[] {
  const m = a.length;
  const n = b.length;
  const lcs = Array.from({ length: m + 1 }, () => new Array<number>(n + 1).fill(0));
  for (let i = m - 1; i >= 0; i--) for (let j = n - 1; j >= 0; j--) lcs[i][j] = a[i] === b[j] ? lcs[i + 1][j + 1] + 1 : Math.max(lcs[i + 1][j], lcs[i][j + 1]);
  const out: string[] = [];
  let i = 0;
  let j = 0;
  while (i < m && j < n) {
    if (a[i] === b[j]) {
      out.push(" " + a[i]);
      i++;
      j++;
    } else if (lcs[i + 1][j] >= lcs[i][j + 1]) out.push("-" + a[i++]);
    else out.push("+" + b[j++]);
  }
  while (i < m) out.push("-" + a[i++]);
  while (j < n) out.push("+" + b[j++]);
  return out;
}

export function diff(plan: Plan, patched: Plan): string {
  const out: string[] = [];
  plan.resource_changes.forEach((old, idx) => {
    const a = old.change.after ?? {};
    const b = patched.resource_changes[idx].change.after ?? {};
    if (deepEqual(a, b)) return;
    const name = old.address.split(".").pop()!;
    const path = `database/${name}.tf`;
    const left = block(old.type, name, a);
    const right = block(old.type, name, b);
    out.push(`--- a/${path}`, `+++ b/${path}`, `@@ -1,${left.length} +1,${right.length} @@`, ...lineDiff(left, right));
  });
  return out.join("\n");
}
