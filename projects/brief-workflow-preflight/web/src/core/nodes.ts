import type { FlowNode, Setup, ToolRow, Workflow } from "./types";

export type Kind = "note" | "trigger" | "logic" | "code" | "service";

const LOGIC = new Set([
  "set", "if", "filter", "switch", "merge", "aggregate", "noOp", "limit", "splitOut", "sort", "removeDuplicates",
  "dateTime", "wait", "splitInBatches", "itemLists", "stopAndError", "markdown", "html", "summarize", "extractFromFile",
  "convertToFile", "crypto", "xml", "compareDatasets", "renameKeys",
]);
/** Steps that hand their input on unchanged. */
export const PASS_THROUGH = new Set([
  "if", "filter", "switch", "merge", "noOp", "limit", "sort", "removeDuplicates", "wait", "splitInBatches", "stopAndError",
]);
const AI_HOSTS = /openai|anthropic|generativelanguage|mistral|cohere|perplexity|stability|replicate|elevenlabs|huggingface|groq|openrouter|deepseek/i;
const AI_TYPES = /^(openAi|anthropic|googleGemini|mistral|ollama|perplexity|agent|chain\w*|informationExtractor|textClassifier|sentimentAnalysis)$|^lmChat|^lm[A-Z]|^openAiAssistant/i;
const READS = new Set(["read", "get", "getAll", "search", "lookup", "download", "list", "executeQuery", "select", "query"]);
/** Services whose operation defaults to reading when the export leaves it out. */
const READS_BY_DEFAULT = new Set(["googleSheets", "airtable", "postgres", "mySql", "readBinaryFile", "rssFeedRead"]);

export const shortType = (node: FlowNode) => node.type.split(".").pop() ?? node.type;

export function kindOf(node: FlowNode): Kind {
  const type = shortType(node);
  if (type === "stickyNote") return "note";
  if (/trigger$/i.test(type) || type === "webhook" || type === "start") return "trigger";
  if (type === "code" || type === "function" || type === "functionItem") return "code";
  return LOGIC.has(type) ? "logic" : "service";
}

export const isPassThrough = (node: FlowNode) => !!node.disabled || (kindOf(node) === "logic" && PASS_THROUGH.has(shortType(node)));
export const isAsk = (node: FlowNode) => !node.disabled && node.parameters.operation === "sendAndWait";
export const isApproval = (node: FlowNode) =>
  isAsk(node) && [undefined, "approval"].includes(node.parameters.responseType as string | undefined);

const at = (value: unknown, ...path: string[]): unknown =>
  path.reduce<unknown>((v, key) => (v && typeof v === "object" ? (v as Record<string, unknown>)[key] : undefined), value);

export const waitCanRunOut = (node: FlowNode) => {
  const limit = at(node.parameters, "options", "limitWaitTime");
  return !!limit && typeof limit === "object" && Object.keys(limit).length > 0;
};
export const canDecline = (node: FlowNode) => at(node.parameters, "approvalOptions", "values", "approvalType") === "double";

export const carriesOnAfterError = (node: FlowNode) =>
  node.onError === "continueRegularOutput" || (node.onError === undefined && node.continueOnFail === true);

export function readsRecords(node: FlowNode): boolean {
  if (node.disabled || kindOf(node) !== "service" || shortType(node) === "httpRequest") return false;
  const operation = node.parameters.operation as string | undefined;
  return operation === undefined ? READS_BY_DEFAULT.has(shortType(node)) : READS.has(operation);
}

/** Models, tools, memory and document stores plugged in under an agent or chain step. */
export function attachedTo(wf: Workflow, name: string, seen = new Set<string>()): FlowNode[] {
  const out: FlowNode[] = [];
  for (const node of wf.nodes) {
    if (seen.has(node.name) || node.disabled) continue;
    const links = Object.entries(wf.connections[node.name] ?? {}).filter(([type]) => type !== "main" && type !== "ai_outputParser");
    if (links.some(([, slots]) => slots.some((slot) => slot?.some((t) => t.node === name)))) {
      seen.add(node.name);
      out.push(node, ...attachedTo(wf, node.name, seen));
    }
  }
  return out;
}

export const isRetriever = (node: FlowNode) => /vectorStore|retriever/i.test(shortType(node));

export function toolKey(node: FlowNode): string {
  if (shortType(node) !== "httpRequest") return kindOf(node) === "code" ? "code that calls out" : shortType(node);
  const url = String(node.parameters.url ?? "").replace(/^=/, "");
  const host = /^https?:\/\/([^/{}:?#]+)(?=[/:?#]|$)/i.exec(url)?.[1];
  return host ? host.toLowerCase() : "an address set while it runs";
}

/** Nothing is known about it, so assume no contract and training on inputs. Unless it is a model or a store, assume outsiders read it. */
export function unknownTool(key: string): ToolRow {
  const writes = AI_HOSTS.test(key) || AI_TYPES.test(key);
  const plugIn = /^(vectorStore|embeddings|memory|retriever|reranker)/i.test(key);
  return { key, name: key, workspace: false, agreement: false, trains: true, keepsDays: 365, writes, reaches: writes || plugIn ? "inside" : "outside" };
}

export const callsOut = (node: FlowNode) =>
  /httpRequest|fetch\s*\(|require\s*\(|axios|urllib|requests\./.test(String(node.parameters.jsCode ?? node.parameters.pythonCode ?? node.parameters.functionCode ?? ""));

export function toolsOf(wf: Workflow, node: FlowNode, setup: Setup): ToolRow[] {
  const kind = kindOf(node);
  if (node.disabled || (kind !== "service" && !(kind === "code" && callsOut(node)))) return [];
  const row = (n: FlowNode) => setup.tools.find((t) => t.key === toolKey(n)) ?? unknownTool(toolKey(n));
  const attached = attachedTo(wf, node.name);
  // An agent or chain step does nothing by itself: what it is given goes to the parts plugged into it.
  const own = attached.length && /^(agent|chain)/i.test(shortType(node)) ? [] : [row(node)];
  return [...new Map([...own, ...attached.map(row)].map((t) => [t.key, t])).values()];
}

export const writesText = (wf: Workflow, node: FlowNode, setup: Setup) =>
  !isAsk(node) && (toolsOf(wf, node, setup).some((t) => t.writes) || (!node.disabled && /^(agent|chain)/i.test(shortType(node))));

/** Every text setting of a step, with the path to it. */
export function texts(value: unknown, path: string[] = []): { path: string[]; value: string }[] {
  if (typeof value === "string") return [{ path, value }];
  if (Array.isArray(value)) return value.flatMap((v, i) => texts(v, [...path, String(i)]));
  if (value && typeof value === "object") return Object.entries(value).flatMap(([k, v]) => texts(v, [...path, k]));
  return [];
}

export function mapTexts<T>(value: T, change: (text: string) => string): T {
  if (typeof value === "string") return change(value) as T;
  if (Array.isArray(value)) return value.map((v) => mapTexts(v, change)) as T;
  if (value && typeof value === "object") {
    return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, mapTexts(v, change)])) as T;
  }
  return value;
}

export interface Condition {
  leftValue?: unknown;
  rightValue?: unknown;
  operator?: { type?: string; operation?: string };
}
export function conditionsOf(node: FlowNode): { all: boolean; list: Condition[]; caseSensitive: boolean } {
  const group = node.parameters.conditions as { combinator?: string; conditions?: Condition[]; options?: { caseSensitive?: boolean } } | undefined;
  return {
    all: (group?.combinator ?? "and") === "and",
    list: Array.isArray(group?.conditions) ? group.conditions : [],
    caseSensitive: group?.options?.caseSensitive !== false,
  };
}

const RECIPIENT_KEYS = /^(sendTo|toEmail|toRecipients|ccList|bccList|ccEmail|bccEmail|ccRecipients|bccRecipients)$/;
export const recipients = (node: FlowNode) => texts(node.parameters).filter((t) => t.path.some((k) => RECIPIENT_KEYS.test(k)));
