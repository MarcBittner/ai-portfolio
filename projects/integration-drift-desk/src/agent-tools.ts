import { operations, scopes } from "./diff.ts";
import type { Json } from "./types.ts";

export function agentTools(spec: Json) {
  return [...operations(spec)]
    .filter(([, op]) => !op.deprecated)
    .map(([key, op]) => {
      const [method, path] = key.split(" ");
      const name = op.operationId ?? `${method}_${path}`.toLowerCase().replace(/[^a-z0-9]+/g, "_");
      return {
        name,
        description: op.summary ?? key,
        requiredScopes: scopes(op),
        annotations: { readOnlyHint: method === "GET", destructiveHint: method === "DELETE" },
        needsHumanApproval: method === "DELETE",
        route: key,
      };
    });
}
