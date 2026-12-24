import type pg from "pg";
import { COMPANY, partSchema } from "../src/callers/company.ts";
import { noAnswers } from "../src/evidence.ts";
import type { Grant } from "../src/grants.ts";
import { hashSecret, secretFor } from "../src/tokens.ts";

export const SECRET = "test-demo-secret";
export const TOKEN = "test-internal";
/** One organisation with the platform and one key, without the 90 days. */
export async function smallOrg(app: pg.Pool, org: string, key = "sync", state = "everything", grants: Grant[] = []) {
  await app.query("insert into org (id) values ($1)", [org]);
  for (const [g, { environments, parts }] of Object.entries(COMPANY)) {
    await app.query("insert into graph values ($1,$2)", [org, g]);
    for (const e of environments) {
      await app.query("insert into environment values ($1,$2,$3,'https://a.example')", [org, g, e]);
      for (const p of parts) await app.query("insert into part values ($1,$2,$3,$4,1,$5)", [org, g, e, p, partSchema(p)]);
    }
  }
  const id = `${org}.${key}`, secret = secretFor(SECRET, id);
  await app.query("insert into api_key (id, org, name, secret_hash, state, grants) values ($1,$2,$3,$4,$5,$6)", [id, org, key, hashSecret(secret), state, JSON.stringify(grants)]);
  await app.query("insert into rollout (org, key, answers) values ($1,$2,$3)", [org, key, noAnswers()]);
  return { id, secret, raw: `${id}.${secret}` };
}
export const listen = async (app: { listen(o: { host: string; port: number }): Promise<string> }) => app.listen({ host: "127.0.0.1", port: 0 });
export async function until<T>(what: () => Promise<T | false | null | undefined>, ms = 15_000, note = "condition"): Promise<T> {
  const end = Date.now() + ms;
  for (;;) {
    const v = await what();
    if (v) return v;
    if (Date.now() > end) throw new Error(`not in time: ${note}`);
    await new Promise((r) => setTimeout(r, 50));
  }
}
