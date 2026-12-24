import { createHash } from "node:crypto";
import { performance } from "node:perf_hooks";
import { execute, GraphQLError, parse, validate, type DocumentNode, type GraphQLFormattedError } from "graphql";
import type { Shape } from "../evidence.ts";
import { allowed, type Grant, type Pair } from "../grants.ts";
import { platformSchema, workOut, type WorkedOut } from "../platform/access.ts";
import { attachResolvers } from "../platform/resolvers.ts";
import type { Store } from "../platform/store.ts";
import { TOKEN_SECONDS } from "../tokens.ts";

export type KeyState = "everything" | "watching" | "narrowed" | "went back";
export interface Credential {
  org: string; keyId: string; keyName: string;
  grants: Grant[];
  /** The proposed permissions. They decide next to the old key and refuse nothing. */
  shadow: Grant[] | null;
  /** What the narrowed key itself holds. A client may have asked for a token with less. */
  held?: Grant[];
  /** A copy made to be attacked. Its refusals are wanted, so they are not counted against the targets. */
  practice?: boolean;
  epoch: number; state: KeyState; via: "key" | "token";
}
export interface CallRecord { at: number; key: string; agent: string; epoch: number; shape: Shape; refused: Pair[]; wouldRefuse: Pair[]; decideUs: number }
export interface CallRequest { credential: Credential; query: string; variables: Record<string, unknown>; operationName?: string | null; agent: string; now: number; listAgeMs: number; span?: Span }
export interface CallResult {
  status: number;
  body: { data?: unknown; errors?: GraphQLFormattedError[] };
  record?: CallRecord;
}
/** Tracing is handed in, so the fast clock can run without it. */
export type Span = <T>(name: string, run: () => T, about?: Record<string, string | number>) => T;
const noSpan: Span = (_n, run) => run();

/** After this time without the list of revoked keys, changes are refused. Reads go on until the token ends. */
export const LIST_MAX_AGE_MS = 30_000;
/** A token ends by itself after five minutes. A key does not, so without the list it gets no longer than a token would. */
export const KEY_MAX_AGE_MS = TOKEN_SECONDS * 1000;

const schema = attachResolvers(platformSchema);
const documents = new Map<string, DocumentNode | GraphQLFormattedError[]>();
function read(query: string) {
  let d = documents.get(query);
  if (d) return d;
  try {
    const doc = parse(query, { maxTokens: 3000 }), errors = validate(schema, doc);
    d = errors.length ? errors.map((e) => e.toJSON()) : doc;
  } catch (e) { d = [e instanceof GraphQLError ? e.toJSON() : { message: "The operation cannot be read." }]; }
  if (documents.size >= 500) documents.delete(documents.keys().next().value!);
  documents.set(query, d);
  return d;
}

/** The first operations of a process are slow until the code is compiled. Do them before anybody waits. */
export function warmUp(queries: string[]) {
  for (let i = 0; i < 150; i++) for (const q of queries) {
    const doc = parse(q);
    if (!validate(schema, doc).length) try { workOut(schema, doc, {}); } catch { /* an operation without its variables */ }
  }
}

const text = (p: Pair) => `${p[0]} ${p[1]}`;
const refusal = (code: string, message: string, path?: (string | number)[], more: Record<string, unknown> = {}): GraphQLFormattedError =>
  ({ message, ...(path ? { path } : {}), extensions: { code, ...more } });

export async function handleCall(req: CallRequest, store: Store): Promise<CallResult> {
  const { credential: who, now } = req, span = req.span ?? noSpan;
  const started = performance.now();
  const doc = span("read the operation", () => read(req.query));
  if (Array.isArray(doc)) return { status: 400, body: { errors: doc } };

  let plan: WorkedOut;
  try {
    plan = span("work out permissions", () => workOut(schema, doc, req.variables, req.operationName));
  } catch (e) {
    return { status: 400, body: { errors: [e instanceof GraphQLError ? e.toJSON() : { message: "The operation cannot be checked." }] } };
  }

  // The whole operation is decided here, before the first resolver runs.
  const verdicts = span("decide", () => new Map(plan.needs.map((n) => [`${n.action} ${n.resource}`, allowed(who.grants, n.action, n.resource)])), { needs: plan.needs.length, later: plan.later.length });
  const refusedNeeds = plan.needs.filter((n) => !verdicts.get(`${n.action} ${n.resource}`));
  const decideUs = Math.round((performance.now() - started) * 1000);

  const seen = new Map<string, Pair>(), refused = new Map<string, Pair>();
  const finish = (status: number, body: CallResult["body"]): CallResult => {
    const pairs = [...seen.values()].sort((a, b) => text(a).localeCompare(text(b)));
    const shape: Shape = { id: createHash("sha1").update(req.query).update(JSON.stringify(pairs)).digest("hex").slice(0, 16), operation: plan.name, kind: plan.kind, document: req.query, pairs };
    const wouldRefuse = who.shadow ? pairs.filter(([a, r]) => !allowed(who.shadow!, a, r)) : [];
    return { status, body, record: { at: now, key: who.keyName, agent: req.agent, epoch: who.epoch, shape, refused: [...refused.values()], wouldRefuse, decideUs } };
  };

  if (who.via === "key" && req.listAgeMs > KEY_MAX_AGE_MS) {
    return finish(403, { errors: [refusal("REVOCATION_LIST_OLD", "This gateway has not seen the list of revoked keys for five minutes. It refuses keys until it does.")] });
  }
  if (plan.kind === "mutation") {
    for (const n of plan.needs) seen.set(`${n.action} ${n.resource}`, [n.action, n.resource]);
    for (const n of refusedNeeds) refused.set(`${n.action} ${n.resource}`, [n.action, n.resource]);
    if (req.listAgeMs > LIST_MAX_AGE_MS) {
      refused.clear();
      return finish(403, { errors: [refusal("REVOCATION_LIST_OLD", "This gateway has not seen the list of revoked keys for 30 seconds. It refuses changes until it does.")] });
    }
    if (refusedNeeds.length) {
      return finish(403, { errors: refusedNeeds.map((n) => refusal("FORBIDDEN", `${n.action} on ${n.resource} is not allowed. Nothing in this operation was run.`, n.path, { action: n.action, resource: n.resource, line: n.line })) });
    }
    if (plan.later.length) {
      return finish(403, { errors: plan.later.map((l) => refusal("RESOURCE_UNKNOWN", `${l.action}: the resource is known only while reading, so this change was not started.`, l.path, { action: l.action, line: l.line })) });
    }
  }

  const check = ([action, resource]: Pair) => {
    const k = `${action} ${resource}`;
    seen.set(k, [action, resource]);
    if (verdicts.get(k) ?? allowed(who.grants, action, resource)) return;
    refused.set(k, [action, resource]);
    throw new GraphQLError(`${action} on ${resource} is not allowed.`, { extensions: { code: "FORBIDDEN", action, resource } });
  };
  const run = (contextValue: unknown) => execute({ schema, document: doc, variableValues: req.variables, operationName: req.operationName, contextValue });

  const answer = await span("run", async () => {
    const auditLog = (first: number) => store.auditLog(who.org, first);
    if (plan.kind === "query") return run({ platform: await store.read(who.org), changes: null, auditLog, check });
    return store.change({ org: who.org, keyId: who.keyId, now }, async (changes) => {
      const value = await run({ platform: changes.platform, changes, auditLog, check });
      return { keep: !value.errors?.length, value };
    });
  });
  const errors = answer.errors?.map((e) => e.toJSON());
  const undone = plan.kind === "mutation" && errors?.length;
  return finish(undone ? 409 : 200, { ...(undone ? {} : { data: answer.data }), ...(errors ? { errors } : {}) });
}
