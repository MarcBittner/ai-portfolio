// Evaluates service control policies against one recorded call, in three values.
// "unknown" means the log does not hold what the rule asks about; it is never folded into yes or no.

export type Tri = "yes" | "no" | "unknown";
type OneOrMany = string | string[];
export type Conditions = Record<string, Record<string, OneOrMany>>;

export interface Statement {
  Sid?: string;
  Effect: "Allow" | "Deny";
  Action?: OneOrMany;
  NotAction?: OneOrMany;
  Resource?: OneOrMany;
  NotResource?: OneOrMany;
  Condition?: Conditions;
}
export interface PolicyDoc { Version: string; Statement: Statement[] }
export interface Policy { id: string; name: string; awsManaged?: boolean; doc: PolicyDoc }

/** Lower-case key name to its values. null: known to be absent. Missing from the map: not known. */
export type Keys = Record<string, string[] | null>;
export interface Target { arn: string | null; keys?: Keys }

export interface Call {
  id: string;
  account: string;
  source: "log" | "recovery plan" | "check";
  service: string;
  action: string | null;
  eventName: string;
  region: string;
  principal: string;
  exempt: string | null;
  keys: Keys;
  targets: Target[];
  count: number;
  lastSeen: string;
  outcome: "ok" | "denied-scp" | "denied";
  raw: unknown;
}

export const list = <T,>(v: T | T[] | undefined): T[] => (v === undefined ? [] : Array.isArray(v) ? v : [v]);
const not = (t: Tri): Tri => (t === "yes" ? "no" : t === "no" ? "yes" : "unknown");
const all = (ts: Tri[]): Tri => (ts.includes("no") ? "no" : ts.includes("unknown") ? "unknown" : "yes");
const any = (ts: Tri[]): Tri => (ts.includes("yes") ? "yes" : ts.includes("unknown") ? "unknown" : "no");
const tri = (b: boolean): Tri => (b ? "yes" : "no");

/** * is any run of characters, ? is one. Goes back only to the last star, so a pattern full of stars stays quick. */
export function glob(pattern: string, value: string): boolean {
  let [p, v, star, from] = [0, 0, -1, 0];
  while (v < value.length) {
    if (pattern[p] === "*") { star = p++; from = v; }
    else if (p < pattern.length && (pattern[p] === "?" || pattern[p] === value[v])) { p++; v++; }
    else if (star >= 0) { p = star + 1; v = ++from; }
    else return false;
  }
  while (pattern[p] === "*") p++;
  return p === pattern.length;
}

function arnGlob(pattern: string, value: string): boolean {
  const cut = (s: string) => { const p = s.split(":"); return [...p.slice(0, 5), p.slice(5).join(":")]; };
  const [p, v] = [cut(pattern), cut(value)];
  return p.length === v.length && p.every((part, i) => glob(part, v[i]));
}

function ipv4(s: string): number | null {
  const m = /^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$/.exec(s);
  if (!m || m.slice(1).some((x) => +x > 255)) return null;
  return m.slice(1).reduce((n, x) => n * 256 + +x, 0);
}
function inRange(cidr: string, ip: string): Tri {
  const [base, bits = "32"] = cidr.split("/");
  const [b, i] = [ipv4(base), ipv4(ip)];
  if (b === null || i === null) return "unknown";
  const size = 2 ** (32 - +bits);
  return tri(Math.floor(b / size) === Math.floor(i / size));
}

const number = (op: (a: number, b: number) => boolean) => (want: string, have: string): Tri => {
  const [w, h] = [Number(want), Number(have)];
  return Number.isNaN(w) || Number.isNaN(h) ? "unknown" : tri(op(h, w));
};
const date = (op: (a: number, b: number) => boolean) => (want: string, have: string): Tri => {
  const ms = (s: string) => (/^\d+$/.test(s) ? +s * 1000 : Date.parse(s));
  const [w, h] = [ms(want), ms(have)];
  return Number.isNaN(w) || Number.isNaN(h) ? "unknown" : tri(op(h, w));
};

type Compare = (want: string, have: string) => Tri;
const OPERATORS: Record<string, { compare: Compare; negated?: boolean }> = {
  StringEquals: { compare: (w, h) => tri(w === h) },
  StringNotEquals: { compare: (w, h) => tri(w === h), negated: true },
  StringEqualsIgnoreCase: { compare: (w, h) => tri(w.toLowerCase() === h.toLowerCase()) },
  StringNotEqualsIgnoreCase: { compare: (w, h) => tri(w.toLowerCase() === h.toLowerCase()), negated: true },
  StringLike: { compare: (w, h) => tri(glob(w, h)) },
  StringNotLike: { compare: (w, h) => tri(glob(w, h)), negated: true },
  ArnEquals: { compare: (w, h) => tri(arnGlob(w, h)) },
  ArnLike: { compare: (w, h) => tri(arnGlob(w, h)) },
  ArnNotEquals: { compare: (w, h) => tri(arnGlob(w, h)), negated: true },
  ArnNotLike: { compare: (w, h) => tri(arnGlob(w, h)), negated: true },
  Bool: { compare: (w, h) => tri(w.toLowerCase() === h.toLowerCase()) },
  IpAddress: { compare: inRange },
  NotIpAddress: { compare: inRange, negated: true },
  NumericEquals: { compare: number((a, b) => a === b) },
  NumericNotEquals: { compare: number((a, b) => a === b), negated: true },
  NumericLessThan: { compare: number((a, b) => a < b) },
  NumericLessThanEquals: { compare: number((a, b) => a <= b) },
  NumericGreaterThan: { compare: number((a, b) => a > b) },
  NumericGreaterThanEquals: { compare: number((a, b) => a >= b) },
  DateEquals: { compare: date((a, b) => a === b) },
  DateNotEquals: { compare: date((a, b) => a === b), negated: true },
  DateLessThan: { compare: date((a, b) => a < b) },
  DateLessThanEquals: { compare: date((a, b) => a <= b) },
  DateGreaterThan: { compare: date((a, b) => a > b) },
  DateGreaterThanEquals: { compare: date((a, b) => a >= b) },
};

function lookup(key: string, call: Call, target: Target, now: string): string[] | null | undefined {
  const k = key.toLowerCase();
  if (k === "aws:currenttime") return [now];
  if (k === "aws:epochtime") return [String(Math.floor(Date.parse(now) / 1000))];
  return target.keys && k in target.keys ? target.keys[k] : call.keys[k];
}

function testCondition(operator: string, wanted: string[], have: string[] | null | undefined): Tri {
  if (operator === "Null") return have === undefined ? "unknown" : tri((have === null) === (String(wanted[0]).toLowerCase() === "true"));
  const set = /^(ForAnyValue|ForAllValues):(.+)$/.exec(operator);
  const bare = (set ? set[2] : operator).replace(/IfExists$/, "");
  const op = OPERATORS[bare];
  if (!op || have === undefined || wanted.some((w) => w.includes("${"))) return "unknown";
  if (have === null) {
    if (operator.endsWith("IfExists")) return "yes";
    if (set) return tri(set[1] === "ForAllValues");
    return tri(!!op.negated);
  }
  const one = (h: string): Tri => { const hit = any(wanted.map((w) => op.compare(w, h))); return op.negated ? not(hit) : hit; };
  return set?.[1] === "ForAnyValue" ? any(have.map(one)) : all(have.map(one));
}

function matchAction(s: Statement, call: Call): Tri {
  const one = (pattern: string): Tri => {
    const p = pattern.toLowerCase();
    if (call.action) return tri(glob(p, call.action.toLowerCase()));
    if (p === "*") return "yes";
    const [service, name = ""] = p.split(":");
    return !glob(service, call.service) ? "no" : name === "*" ? "yes" : "unknown";
  };
  return s.NotAction !== undefined ? not(any(list(s.NotAction).map(one))) : any(list(s.Action).map(one));
}

function matchResource(s: Statement, target: Target): Tri {
  const one = (pattern: string): Tri => (pattern === "*" ? "yes" : target.arn === null || pattern.includes("${") ? "unknown" : tri(glob(pattern, target.arn)));
  return s.NotResource !== undefined ? not(any(list(s.NotResource).map(one))) : any(list(s.Resource).map(one));
}

export interface Match { result: Tri; missing: string[]; why: string }

export function statementMatches(s: Statement, call: Call, target: Target, now: string): Match {
  const action = matchAction(s, call);
  const resource = matchResource(s, target);
  const missing: string[] = [];
  let odd = "";
  const conditions = Object.entries(s.Condition ?? {}).flatMap(([operator, keys]) =>
    Object.entries(keys).map(([key, wanted]) => {
      const have = lookup(key, call, target, now);
      const t = testCondition(operator, list(wanted).map(String), have);
      if (t === "unknown") {
        if (have === undefined) missing.push(key);
        else odd = `the condition ${operator} on ${key} cannot be evaluated here`;
      }
      return t;
    }));
  const result = all([action, resource, ...conditions]);
  const why = result !== "unknown" ? "" : action === "unknown" ? `the log event ${call.eventName} does not name one IAM action` : resource === "unknown" ? "the log does not name the resource" : odd;
  return { result, missing: result === "unknown" && !why ? missing : [], why };
}

export interface Level { id: string; name: string; policies: Policy[] }
export interface Cause {
  kind: "deny" | "no-allow";
  sure: boolean;
  nodeId: string;
  nodeName: string;
  policyId: string | null;
  policyName: string | null;
  sid: string | null;
  missing: string[];
  why: string;
}
export interface Decision { result: "allowed" | "blocked" | "unknown"; causes: Cause[] }

export const causeKey = (c: Cause) => [c.kind, c.nodeId, c.policyId, c.sid, c.sure].join("|");

/** Every level from the root to the account must allow the call, and no level may deny it. */
export function decide(levels: Level[], call: Call, now: string): Decision {
  if (call.exempt) return { result: "allowed", causes: [] };
  const causes = new Map<string, Cause>();
  const add = (c: Cause) => { if (!causes.has(causeKey(c))) causes.set(causeKey(c), c); };
  for (const target of call.targets) {
    for (const level of levels) {
      const allows: Match[] = [];
      for (const policy of level.policies) {
        for (const s of policy.doc.Statement) {
          const m = statementMatches(s, call, target, now);
          if (s.Effect === "Allow") allows.push(m);
          else if (m.result !== "no")
            add({ kind: "deny", sure: m.result === "yes", nodeId: level.id, nodeName: level.name, policyId: policy.id, policyName: policy.name, sid: s.Sid ?? null, missing: m.missing, why: m.why });
        }
      }
      const allowed = any(allows.map((m) => m.result));
      if (allowed !== "yes")
        add({ kind: "no-allow", sure: allowed === "no", nodeId: level.id, nodeName: level.name, policyId: null, policyName: null, sid: null,
          missing: [...new Set(allows.flatMap((m) => m.missing))], why: allows.find((m) => m.why)?.why ?? "" });
    }
  }
  const found = [...causes.values()];
  const sure = found.filter((c) => c.sure);
  if (sure.length) return { result: "blocked", causes: sure };
  return { result: found.length ? "unknown" : "allowed", causes: found };
}
