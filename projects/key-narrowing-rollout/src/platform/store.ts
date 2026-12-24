import { parse } from "graphql";
import type { Place } from "./access.ts";
import type { Universe } from "../grants.ts";

export interface PartState { version: number; schema: string }
export interface EnvironmentState { routing: string; parts: Map<string, PartState> }

/** What one organisation has. The same object for the database and for the fast clock. */
export class Platform {
  graphs = new Map<string, Map<string, EnvironmentState>>();
  members = new Set<string>();
  keys = new Set<string>();
  usage = new Map<string, number>();

  environment(p: Place) { return this.graphs.get(p.graph ?? "")?.get(p.environment ?? ""); }
  part(p: Place) { return this.environment(p)?.parts.get(p.part ?? ""); }

  universe(): Universe {
    const envs: string[] = [], parts: string[] = [];
    for (const [g, es] of this.graphs) for (const [e, env] of es) {
      envs.push(`${g}/${e}`);
      for (const p of env.parts.keys()) parts.push(`${g}/${e}/${p}`);
    }
    envs.sort(); parts.sort();
    return {
      "schema.read": parts, "schema.check": parts, "schema.publish": parts,
      "environment.create": envs, "environment.delete": envs, "usage.read": envs, "usage.report": envs, "routing.write": envs,
      "member.invite": ["org"], "key.create": ["org"], "key.revoke": ["org"], "audit.export": ["org"],
    };
  }
}

export type Write =
  | { t: "part"; graph: string; environment: string; part: string; version: number; schema: string }
  | { t: "environment+"; graph: string; environment: string; routing: string }
  | { t: "environment-"; graph: string; environment: string }
  | { t: "routing"; graph: string; environment: string; routing: string }
  | { t: "member"; email: string }
  | { t: "key+"; id: string; name: string }
  | { t: "key-"; id: string }
  | { t: "usage"; graph: string; environment: string; requests: number };

/** Apply one write to the state in memory; the answer undoes it. */
export function apply(p: Platform, w: Write): () => void {
  switch (w.t) {
    case "part": {
      const parts = p.environment(w)!.parts, old = parts.get(w.part);
      parts.set(w.part, { version: w.version, schema: w.schema });
      return () => { if (old) parts.set(w.part, old); else parts.delete(w.part); };
    }
    case "environment+": {
      const g = p.graphs.get(w.graph)!;
      g.set(w.environment, { routing: w.routing, parts: new Map() });
      return () => g.delete(w.environment);
    }
    case "environment-": {
      const g = p.graphs.get(w.graph)!, old = g.get(w.environment)!;
      g.delete(w.environment);
      return () => g.set(w.environment, old);
    }
    case "routing": {
      const e = p.environment(w)!, old = e.routing;
      e.routing = w.routing;
      return () => { e.routing = old; };
    }
    case "member": p.members.add(w.email); return () => p.members.delete(w.email);
    case "key+": p.keys.add(w.id); return () => p.keys.delete(w.id);
    case "key-": p.keys.delete(w.id); return () => p.keys.add(w.id);
    case "usage": {
      const k = `${w.graph}/${w.environment}`, old = p.usage.get(k) ?? 0;
      p.usage.set(k, old + w.requests);
      return () => p.usage.set(k, old);
    }
  }
}

export interface AuditRow { at: number; action: string; resourceType: string; resourceId: string; actorType: "api_key" | "person" | "system"; keyId: string; graphId: string }
export interface Actor { org: string; keyId: string; now: number }

export class StoreError extends Error {
  code: "NOT_FOUND" | "ALREADY_EXISTS" | "NOT_VALID";
  constructor(code: StoreError["code"], message: string) { super(message); this.code = code; }
}

const NAME = /^[a-z0-9][a-z0-9-]{0,62}$/;

/** The changes of one operation. Nothing is final until the store has written every row together with its audit rows. */
export class Changes {
  writes: Write[] = [];
  audit: AuditRow[] = [];
  private undo: (() => void)[] = [];
  platform: Platform;
  private actor: Actor;
  constructor(platform: Platform, actor: Actor) { this.platform = platform; this.actor = actor; }

  private write(w: Write) { this.undo.push(apply(this.platform, w)); this.writes.push(w); }
  private record(action: string, resourceType: string, resourceId: string, graphId = "") {
    this.audit.push({ at: this.actor.now, action, resourceType, resourceId, actorType: "api_key", keyId: this.actor.keyId, graphId });
  }
  rollback() { while (this.undo.length) this.undo.pop()!(); }

  private environmentOf(p: Place) {
    const e = this.platform.environment(p);
    if (!e) throw new StoreError("NOT_FOUND", `There is no environment ${p.graph}/${p.environment}.`);
    return e;
  }
  check(p: Place, schema: string): { ok: boolean; problem: string | null } {
    this.environmentOf(p);
    this.record("schema.check", "part", `${p.graph}/${p.environment}/${p.part}`, p.graph!);
    try { parse(schema, { maxTokens: 5000 }); return { ok: true, problem: null }; } catch (e) { return { ok: false, problem: (e as Error).message }; }
  }
  publish(p: Place, schema: string): PartState {
    const env = this.environmentOf(p);
    if (!NAME.test(p.part!)) throw new StoreError("NOT_VALID", "A name has small letters, digits and hyphens.");
    try { parse(schema, { maxTokens: 5000 }); } catch (e) { throw new StoreError("NOT_VALID", (e as Error).message); }
    const version = (env.parts.get(p.part!)?.version ?? 0) + 1;
    this.write({ t: "part", graph: p.graph!, environment: p.environment!, part: p.part!, version, schema });
    this.record("schema.publish", "part", `${p.graph}/${p.environment}/${p.part}`, p.graph!);
    return { version, schema };
  }
  createEnvironment(graph: string, name: string) {
    if (!this.platform.graphs.has(graph)) throw new StoreError("NOT_FOUND", `There is no graph ${graph}.`);
    if (!NAME.test(name)) throw new StoreError("NOT_VALID", "A name has small letters, digits and hyphens.");
    if (this.platform.environment({ graph, environment: name })) throw new StoreError("ALREADY_EXISTS", `${graph}/${name} exists.`);
    this.write({ t: "environment+", graph, environment: name, routing: `https://${name}.${graph}.example` });
    this.record("environment.create", "environment", `${graph}/${name}`, graph);
  }
  deleteEnvironment(graph: string, name: string) {
    this.environmentOf({ graph, environment: name });
    this.write({ t: "environment-", graph, environment: name });
    this.record("environment.delete", "environment", `${graph}/${name}`, graph);
  }
  changeRouting(graph: string, environment: string, url: string) {
    this.environmentOf({ graph, environment });
    this.write({ t: "routing", graph, environment, routing: url });
    this.record("routing.write", "environment", `${graph}/${environment}`, graph);
  }
  invite(email: string) {
    this.write({ t: "member", email });
    this.record("member.invite", "organisation", "org");
  }
  createKey(name: string): string {
    if (!NAME.test(name)) throw new StoreError("NOT_VALID", "A name has small letters, digits and hyphens.");
    const id = `${this.actor.org}.${name}`;
    if (this.platform.keys.has(id)) throw new StoreError("ALREADY_EXISTS", `The key ${name} exists.`);
    this.write({ t: "key+", id, name });
    this.record("key.create", "organisation", "org");
    return id;
  }
  revokeKey(id: string) {
    if (!this.platform.keys.has(id)) throw new StoreError("NOT_FOUND", "There is no such key.");
    this.write({ t: "key-", id });
    this.record("key.revoke", "organisation", "org");
  }
  /** Counted per hour, not audited: a report about traffic changes nothing on the platform. */
  report(graph: string, environment: string, requests: number) {
    this.environmentOf({ graph, environment });
    if (requests < 0) throw new StoreError("NOT_VALID", "Requests cannot be negative.");
    this.write({ t: "usage", graph, environment, requests });
  }
}

export interface AuditEntry { at: string; action: string; resource: string; actor: string }
export interface Store {
  read(org: string): Platform | Promise<Platform>;
  auditLog(org: string, first: number): AuditEntry[] | Promise<AuditEntry[]>;
  /** Run `work`; keep its writes and audit rows together, or none of them. `work` says whether to keep. */
  change<T>(actor: Actor, work: (c: Changes) => Promise<{ keep: boolean; value: T }>): Promise<T>;
}
