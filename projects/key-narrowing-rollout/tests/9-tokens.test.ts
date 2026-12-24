import { exportJWK, generateKeyPair, SignJWT, decodeJwt } from "jose";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { createControl } from "../src/control/server.ts";
import { createGateway } from "../src/gateway/server.ts";
import type { Grant } from "../src/grants.ts";
import { AUDIENCE, ISSUER, toDetails, within } from "../src/tokens.ts";
import { freshDatabase } from "./pg.ts";
import { listen, SECRET, smallOrg, TOKEN, until } from "./platform.ts";

const narrow: Grant[] = [{ action: "usage.read", kind: "list", resources: ["shop/prod", "shop/staging"] }];

describe("9. tokens", () => {
  let db: Awaited<ReturnType<typeof freshDatabase>>, g: Awaited<ReturnType<typeof createGateway>>, c: Awaited<ReturnType<typeof createControl>>, gw: string, ctl: string;
  let mine: CryptoKey, key: { id: string; secret: string; raw: string };
  beforeAll(async () => {
    db = await freshDatabase();
    c = await createControl({ databaseUrl: db.appUrl, gateways: { A: "http://127.0.0.1:1" }, internalToken: TOKEN, demoSecret: SECRET, port: 0 });
    ctl = await listen(c.app);
    g = await createGateway({ name: "A", databaseUrl: db.appUrl, controlUrl: ctl, internalToken: TOKEN });
    gw = await listen(g.app);
    const pair = await generateKeyPair("ES256", { extractable: true });
    mine = pair.privateKey;
    await db.app.query("insert into signing_key (kid, jwk) values ('known', $1)", [await exportJWK(pair.publicKey)]);
    key = await smallOrg(db.app, "tok", "sync", "narrowed", narrow);
  });
  afterAll(async () => { await g.stop(); await c.stop(); await db.drop(); });

  const token = async (k: { id: string; secret: string }, details: unknown, more: Record<string, string> = {}) => {
    const r = await fetch(`${ctl}/oauth/token`, { method: "POST", headers: { authorization: `Basic ${Buffer.from(`${k.id}:${k.secret}`).toString("base64")}`, "content-type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({ grant_type: "client_credentials", ...(details ? { authorization_details: JSON.stringify(details) } : {}), ...more }) });
    return { status: r.status, body: (await r.json()) as any };
  };
  const use = async (jwt: string, query = `{ graph(id: "shop") { environment(name: "prod") { usage { requests } } } }`) => {
    const r = await fetch(`${gw}/graphql`, { method: "POST", headers: { "content-type": "application/json", authorization: `Bearer ${jwt}` }, body: JSON.stringify({ query }) });
    const body = (await r.json()) as any;
    return { status: r.status, code: body.errors?.[0]?.extensions?.code, data: body.data };
  };
  const sign = (o: { kid?: string; aud?: string; iss?: string; exp?: string | number; typ?: string; signer?: CryptoKey; claims?: object }) =>
    new SignJWT({ epoch: 1, authorization_details: toDetails(narrow), ...o.claims }).setProtectedHeader({ alg: "ES256", kid: o.kid ?? "known", typ: o.typ ?? "at+jwt" })
      .setSubject(key.id).setIssuer(o.iss ?? ISSUER).setAudience(o.aud ?? AUDIENCE).setIssuedAt().setExpirationTime(o.exp ?? "5m").sign(o.signer ?? mine);

  it("client credentials buy a five minute token that carries the permissions", async () => {
    const r = await token(key, [{ type: "graph_permission" }]);
    expect(r.status).toBe(200);
    expect(r.body).toMatchObject({ expires_in: 300, token_type: "Bearer" });
    const claims = decodeJwt(r.body.access_token);
    expect(claims).toMatchObject({ aud: AUDIENCE, sub: key.id, epoch: 1, authorization_details: [{ type: "graph_permission", actions: ["usage.read"], kind: "list", resources: ["shop/prod", "shop/staging"] }] });
    expect(claims.exp! - claims.iat!).toBe(300);
    expect((await use(r.body.access_token)).data.graph.environment.usage.requests).toBe(0);
  });
  it("a token can be asked for with less, never with more", async () => {
    const detail = (resources: string[], action = "usage.read", kind = "list") => [{ type: "graph_permission", actions: [action], kind, resources }];
    const less = await token(key, detail(["shop/staging"]));
    expect(less.status).toBe(200);
    expect(await use(less.body.access_token)).toMatchObject({ code: "FORBIDDEN" });
    expect((await db.owner.query("select state from api_key where id = $1", [key.id])).rows[0].state).toBe("narrowed");
    for (const more of [detail(["shop/prod", "shop/dev"]), detail(["shop/prod"], "schema.publish"), detail(["*"], "usage.read", "all"), detail(["shop/"], "usage.read", "prefix")]) {
      expect(await token(key, more)).toMatchObject({ status: 400, body: { error: "invalid_authorization_details" } });
    }
  });
  it("without details, or with a wrong secret, there are no rights", async () => {
    expect(await use((await token(key, null)).body.access_token)).toMatchObject({ code: "FORBIDDEN" });
    expect((await token({ ...key, secret: "wrong-secret-wrong-secret" }, [{ type: "graph_permission" }])).status).toBe(401);
    expect((await token(key, [{ type: "graph_permission" }], { resource: "urn:other" })).status).toBe(400);
  });
  it("wrong signer, audience, issuer, type; expired; not a token", async () => {
    expect((await use(await sign({}))).status).toBe(200);
    const other = (await generateKeyPair("ES256")).privateKey;
    for (const bad of [sign({ signer: other }), sign({ kid: "unknown" }), sign({ aud: "urn:other" }), sign({ iss: "https://other.example" }), sign({ typ: "JWT" })]) expect(await use(await bad)).toMatchObject({ status: 401, code: "UNAUTHENTICATED" });
    expect(await use(await sign({ exp: Math.floor(Date.now() / 1000) - 5 }))).toMatchObject({ status: 401, code: "TOKEN_EXPIRED" });
    expect(await use(await sign({ claims: { epoch: 7 } }))).toMatchObject({ status: 401, code: "TOKEN_OUTDATED" });
    expect((await use("abc")).status).toBe(401);
  });
  it("revoked: token and key are refused, and no new token is given", async () => {
    const k = await smallOrg(db.app, "tokrev", "sync", "narrowed", narrow), t = (await token(k, [{ type: "graph_permission" }])).body.access_token;
    expect((await use(t)).status).toBe(200);
    await db.app.query("with x as (update api_key set revoked_at = now(), changed_at = now() where id = $1 returning id) select pg_notify('key_changed', id) from x", [k.id]);
    await until(async () => (await use(t)).code === "REVOKED", 3000);
    expect((await token(k, [{ type: "graph_permission" }])).status).toBe(401);
  });
  it("what counts as less", () => {
    const held: Grant[] = [{ action: "a", kind: "prefix", resources: ["shop/pr-"] }, { action: "b", kind: "all", resources: ["*"] }];
    const one = (action: string, kind: Grant["kind"], ...resources: string[]) => within(held, { action, kind, resources });
    expect([one("a", "one", "shop/pr-1"), one("a", "prefix", "shop/pr-1"), one("b", "all", "*"), one("b", "one", "x")]).toEqual([true, true, true, true]);
    expect([one("a", "one", "shop/prod"), one("a", "prefix", "shop/"), one("a", "prefix", ""), one("a", "all", "*"), one("*", "all", "*"), one("c", "one", "x")]).toEqual([false, false, false, false, false, false]);
  });
});
