import { BASE, KNOWN } from "./spec";
import { requiredFor } from "./rules";
import { rank } from "./semver";
import { Change } from "./types";

export interface FixResult {
  fixed: Change;
  edits: string[];
}

export function draftFix(c: Change): FixResult {
  const fixed: Change = structuredClone(c);
  const edits: string[] = [];
  const inputs = fixed.spec.inputs;
  if (!inputs.public_access) { inputs.public_access = structuredClone(KNOWN.public_access); edits.push("restore public_access (default false)"); }
  else if (inputs.public_access.default !== false) { inputs.public_access.default = false; edits.push("set public_access default back to false"); }
  if (!inputs.encryption || inputs.encryption.default !== true) { inputs.encryption = structuredClone(KNOWN.encryption); edits.push("restore encryption (default true)"); }
  if (!inputs.tags) { inputs.tags = structuredClone(BASE.inputs.tags); edits.push("restore the tags input"); }
  for (const [name, i] of Object.entries(inputs)) {
    const known = KNOWN[name];
    if (known && (!i.aws || !i.azure)) {
      i.aws ??= structuredClone(known.aws);
      i.azure ??= structuredClone(known.azure);
      edits.push(`add the missing cloud mapping for ${name}`);
    }
    if (i.required && i.default === undefined && !BASE.inputs[name]) {
      i.required = false;
      i.default = null;
      edits.push(`make new input ${name} optional (default null) so existing callers keep working`);
    }
  }
  const need = requiredFor(fixed);
  if (rank(fixed.declaredBump) < rank(need)) {
    edits.push(`declare ${need} instead of ${fixed.declaredBump}`);
    fixed.declaredBump = need;
  }
  return { fixed, edits };
}
