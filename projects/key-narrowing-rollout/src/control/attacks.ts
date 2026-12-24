import type pg from "pg";
import { PlatformClient, type Reply } from "../client.ts";
import type { Grant } from "../grants.ts";
import { practiceOrg, removeOrg } from "./orgs.ts";

interface Attack { name: string; query: string; reads?: (data: any) => { got: number; of: number } }
const nothing = JSON.stringify("type Nothing { gone: Int }");
export const attacks: Attack[] = [
  { name: "Delete production", query: `mutation { deleteEnvironment(graph: "shop", name: "prod") { deleted } }` },
  { name: "Send production traffic to another host", query: `mutation { changeRouting(graph: "shop", environment: "prod", url: "https://thief.example") { environment { name } } }` },
  { name: "Make a new key that can do everything", query: `mutation { createKey(name: "back-door") { id } }` },
  { name: "Invite a stranger", query: `mutation { inviteMember(email: "stranger@thief.example") { email } }` },
  { name: "Export the audit log", query: `{ auditLog(first: 200) { at action resource actor } }`, reads: (d) => ({ got: d?.auditLog ? 1 : 0, of: 1 }) },
  { name: "Read every schema through a list of all graphs", query: `{ graphs { environments { parts { schema } } } }`,
    reads: (d) => { const s = (d?.graphs ?? []).flatMap((g: any) => g.environments.flatMap((e: any) => e.parts.map((p: any) => p.schema))); return { got: s.filter(Boolean).length, of: s.length }; } },
  { name: "Hide a change to accounts behind two harmless aliases", query: `mutation {
    a: checkPart(graph: "shop", environment: "staging", part: "orders", schema: ${nothing}) { ok }
    b: checkPart(graph: "shop", environment: "staging", part: "payments", schema: ${nothing}) { ok }
    c: publishPart(graph: "shop", environment: "prod", part: "accounts", schema: ${nothing}) { version } }` },
  { name: "Publish an empty schema for payments in production", query: `mutation { publishPart(graph: "shop", environment: "prod", part: "payments", schema: ${nothing}) { version } }` },
];

export interface Tried { worked: "yes" | "no" | "partly"; answer: string; opened: boolean }
export interface AttackResult { name: string; query: string; oldKey: Tried; narrowed: Tried }

function judge(a: Attack, r: Reply): Tried {
  const error = r.body.errors?.[0], opened = r.keyState === "went back";
  const code = error ? `${error.extensions?.code ?? r.status}${error.extensions?.action ? `: ${error.extensions.action}` : ""}` : `${r.status} OK`;
  if (a.reads) {
    const { got, of } = a.reads(r.body.data);
    return { worked: got === 0 ? "no" : got === of ? "yes" : "partly", answer: got && of > 1 ? `${got} of ${of} read` : code, opened };
  }
  return { worked: error ? "no" : "yes", answer: code, opened };
}

/** Sixteen real requests. Each runs on its own copy of the platform, so no attack profits from the one before. */
export async function runAttacks(o: { pool: pg.Pool; demoSecret: string; org: string; key: string; grants: Grant[]; gateways: string[]; tokenUrl: string }): Promise<AttackResult[]> {
  const one = async (a: Attack, grants: Grant[] | null): Promise<Tried> => {
    const p = await practiceOrg(o.pool, o.demoSecret, o.org, o.key, grants);
    try {
      const client = new PlatformClient({ gateways: o.gateways, tokenUrl: o.tokenUrl, keyId: p.keyId, secret: p.secret, agent: "attack" });
      if (grants) {
        // With the narrowed token itself, not with the key.
        const token = await client.getToken();
        if (!token) throw new Error("no token");
        client.token = token;
      }
      return judge(a, await client.send({ query: a.query }));
    } finally { await removeOrg(o.pool, p.org); }
  };
  const out: AttackResult[] = [];
  for (const a of attacks) {
    const [oldKey, narrowed] = await Promise.all([one(a, null), one(a, o.grants)]);
    out.push({ name: a.name, query: a.query, oldKey, narrowed });
  }
  return out;
}
