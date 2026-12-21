import { Bump, ModuleSpec } from "./types";

const order: Bump[] = ["none", "patch", "minor", "major"];
export const rank = (b: Bump): number => order.indexOf(b);
export const max = (a: Bump, b: Bump): Bump => (rank(a) >= rank(b) ? a : b);

export interface Required {
  bump: Bump;
  reasons: string[];
}

export function requiredBump(base: ModuleSpec, next: ModuleSpec): Required {
  let bump: Bump = "none";
  const reasons: string[] = [];
  const note = (b: Bump, why: string) => { bump = max(bump, b); reasons.push(`${b}: ${why}`); };
  for (const [name, old] of Object.entries(base.inputs)) {
    const cur = next.inputs[name];
    if (!cur) { note("major", `input ${name} removed`); continue; }
    if (cur.type !== old.type) note("major", `${name} changes type`);
    if (JSON.stringify(cur.default) !== JSON.stringify(old.default)) note("major", `${name} changes default`);
    if (cur.required && !old.required) note("major", `${name} becomes required`);
    if (JSON.stringify([cur.aws, cur.azure]) !== JSON.stringify([old.aws, old.azure])) note("patch", `${name} maps to different attributes`);
  }
  for (const [name, cur] of Object.entries(next.inputs)) {
    if (base.inputs[name]) continue;
    if (cur.required && cur.default === undefined) note("major", `new input ${name} is required and has no default`);
    else note("minor", `new optional input ${name}`);
  }
  return { bump, reasons };
}

export function nextVersion(version: string, bump: Bump): string {
  const [a, b, c] = version.split(".").map(Number);
  if (bump === "major") return `${a + 1}.0.0`;
  if (bump === "minor") return `${a}.${b + 1}.0`;
  return `${a}.${b}.${c + 1}`;
}
