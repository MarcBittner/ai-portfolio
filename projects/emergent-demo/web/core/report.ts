import { audit, budgetRows, type Finding, type Metrics } from "./audit";
import { TOKEN_SET, type UiNode } from "./schema";
import { count } from "./tree";

function digest(s: string): string {
  let h = 0x811c9dc5;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 0x01000193) >>> 0;
  return h.toString(16).padStart(8, "0");
}

export interface PublishReport {
  synthetic: true;
  app: string;
  tokenSet: string;
  treeDigest: string;
  nodes: number;
  clean: boolean;
  findings: Array<Pick<Finding, "rule" | "group" | "nodeId" | "message">>;
  budgets: ReturnType<typeof budgetRows>;
}

export function buildReport(app: string, page: UiNode, metrics: Metrics): PublishReport {
  const findings = audit(page, metrics);
  return {
    synthetic: true,
    app,
    tokenSet: TOKEN_SET,
    treeDigest: digest(JSON.stringify(page)),
    nodes: count(page),
    clean: findings.length === 0,
    findings: findings.map(({ rule, group, nodeId, message }) => ({ rule, group, nodeId, message })),
    budgets: budgetRows(page, metrics),
  };
}
