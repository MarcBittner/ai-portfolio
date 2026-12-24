import { randomBytes } from "node:crypto";
import { exportJWK, generateKeyPair } from "jose";
import { errors, Provider, type Configuration, type KoaContextWithOIDC } from "oidc-provider";
import type pg from "pg";
import { everything, readGrants, type Grant } from "../grants.ts";
import { AUDIENCE, DETAIL, fromDetails, ISSUER, sameSecret, TOKEN_SECONDS, toDetails, within } from "../tokens.ts";

interface Row { epoch: number; held: Grant[] }

/** The token service. A key is an OAuth client; its token carries what the key may do as authorization_details (RFC 9396). */
export async function tokenService(pool: pg.Pool) {
  const { privateKey, publicKey } = await generateKeyPair("ES256", { extractable: true });
  const kid = randomBytes(8).toString("hex");
  await pool.query("insert into signing_key (kid, jwk) values ($1,$2)", [kid, { ...(await exportJWK(publicKey)), kid, alg: "ES256", use: "sig" }]);
  // Tokens end after five minutes, so an old public key is of no use after that.
  await pool.query("delete from signing_key where created_at < now() - interval '1 day'");

  // One row per request: permissions and their number must come from the same moment.
  const rows = new WeakMap<object, Promise<Row>>();
  const rowOf = (ctx: KoaContextWithOIDC, clientId: string) => {
    let r = rows.get(ctx);
    if (!r) rows.set(ctx, (r = pool.query("select epoch, state, grants from api_key where id = $1 and revoked_at is null", [clientId]).then(({ rows: [k] }) => {
      if (!k) throw new errors.InvalidClient("this key was revoked");
      return { epoch: k.epoch as number, held: k.state === "narrowed" ? readGrants(k.grants) : everything };
    })));
    return r;
  };

  class Adapter {
    private model: string;
    constructor(model: string) { this.model = model; }
    async find(id: string) {
      if (this.model !== "Client") return undefined;
      const { rows: [k] } = await pool.query("select id, secret_hash from api_key where id = $1 and revoked_at is null", [id]);
      return k && {
        client_id: k.id, client_secret: k.secret_hash, grant_types: ["client_credentials"], redirect_uris: [], response_types: [],
        token_endpoint_auth_method: "client_secret_basic", id_token_signed_response_alg: "ES256", authorization_details_types: [DETAIL],
      };
    }
    // Access tokens are signed, not stored; nothing else is issued.
    async upsert() {} async consume() {} async destroy() {} async revokeByGrantId() {}
    async findByUid() { return undefined; } async findByUserCode() { return undefined; }
  }

  const configuration = {
    adapter: Adapter,
    jwks: { keys: [{ ...(await exportJWK(privateKey)), kid, alg: "ES256", use: "sig" }] },
    clientAuthMethods: ["client_secret_basic"], responseTypes: [], scopes: [],
    ttl: { ClientCredentials: TOKEN_SECONDS },
    features: {
      devInteractions: { enabled: false }, clientCredentials: { enabled: true }, userinfo: { enabled: false }, rpInitiatedLogout: { enabled: false },
      resourceIndicators: {
        enabled: true, defaultResource: () => AUDIENCE, useGrantedResource: () => true,
        getResourceServerInfo: (_c: unknown, resource: string) => {
          if (resource !== AUDIENCE) throw new errors.InvalidTarget();
          return { scope: "", audience: AUDIENCE, accessTokenTTL: TOKEN_SECONDS, accessTokenFormat: "jwt", jwt: { sign: { alg: "ES256" } } };
        },
      },
      richAuthorizationRequests: {
        enabled: true,
        types: {
          [DETAIL]: {
            // A detail without actions asks for everything the key has. One with actions may ask for less, never for more.
            async validate(ctx: KoaContextWithOIDC, detail: Record<string, unknown>, client: { clientId: string }) {
              if (detail.actions === undefined) return;
              const want = fromDetails([detail]), { held } = await rowOf(ctx, client.clientId);
              if (!want.length || !want.every((g) => within(held, g))) throw new errors.InvalidAuthorizationDetails("this key may not have these permissions");
            },
          },
        },
        async authorizationDetailsForAccessToken(ctx: KoaContextWithOIDC, token: { clientId?: string }) {
          const asked = JSON.parse(String(ctx.oidc.params!.authorization_details)) as Record<string, unknown>[];
          if (asked.some((d) => d.actions === undefined)) return toDetails((await rowOf(ctx, token.clientId!)).held);
          return toDetails(fromDetails(asked));
        },
        authorizationDetailsForGrantSource: () => [],
        authorizationDetailsForIntrospection: () => [],
      },
    },
    extraTokenClaims: async (ctx: KoaContextWithOIDC, token: { clientId?: string }) => ({ epoch: (await rowOf(ctx, token.clientId!)).epoch }),
  };
  const provider = new Provider(ISSUER, configuration as unknown as Configuration);
  provider.proxy = true;
  (provider.Client.prototype as unknown as { compareClientSecret(s: string): boolean }).compareClientSecret = function (this: { clientSecret?: string }, secret) {
    return sameSecret(secret, this.clientSecret ?? "");
  };
  return provider;
}
