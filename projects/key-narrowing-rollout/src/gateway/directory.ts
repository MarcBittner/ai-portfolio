import type pg from "pg";
import { decodeProtectedHeader, errors, importJWK, jwtVerify, type JWK } from "jose";
import { everything, readGrants, type Grant } from "../grants.ts";
import { AUDIENCE, fromDetails, ISSUER, sameSecret } from "../tokens.ts";
import type { Credential, KeyState } from "./handle.ts";

interface Row { practice: boolean; id: string; org: string; name: string; secretHash: string; state: KeyState; epoch: number; grants: Grant[]; revoked: boolean }
export class Refused extends Error {
  code: string;
  constructor(code: string, message: string) { super(message); this.code = code; }
}

const COLUMNS = "id, org, name, secret_hash, state, epoch, grants, revoked_at, (select practice from org where org.id = api_key.org) as practice";
const MAX_ROWS = 5000;

/** What this gateway knows about keys. NOTIFY brings changes at once, a check every two seconds finds what was missed. */
export class Directory {
  private rows = new Map<string, Row>();
  private jwks = new Map<string, Awaited<ReturnType<typeof importJWK>>>();
  /** When this gateway learned of the current state of a key. */
  applied = new Map<string, { epoch: number; revoked: boolean; at: number }>();
  private listSeen = -Infinity;
  private pool: pg.Pool;
  constructor(pool: pg.Pool) { this.pool = pool; }

  /** Milliseconds since control last confirmed the list of revoked keys, as far as this gateway knows. */
  listAgeMs(now = Date.now()) { return now - this.listSeen; }

  async load(id: string): Promise<Row | null> {
    const { rows: [r] } = await this.pool.query(`select ${COLUMNS} from api_key where id = $1`, [id]);
    if (!r) { this.rows.delete(id); return null; }
    return this.put(r);
  }
  /** Before the first call arrives, so that no call waits for the database to learn who is calling. */
  async loadAll(org: string) {
    const { rows } = await this.pool.query(`select ${COLUMNS} from api_key where org = $1`, [org]);
    for (const r of rows) this.put(r);
  }
  private put(r: any): Row {
    const row: Row = { practice: r.practice, id: r.id, org: r.org, name: r.name, secretHash: r.secret_hash, state: r.state, epoch: r.epoch, grants: readGrants(r.grants), revoked: r.revoked_at !== null };
    const old = this.applied.get(r.id);
    if (old && old.epoch > row.epoch) return this.rows.get(r.id) ?? row;
    if (!old || old.epoch !== row.epoch || old.revoked !== row.revoked) this.applied.set(r.id, { epoch: row.epoch, revoked: row.revoked, at: Date.now() });
    if (this.rows.size >= MAX_ROWS) { const first = this.rows.keys().next().value!; this.rows.delete(first); this.applied.delete(first); }
    this.rows.set(r.id, row);
    return row;
  }
  async changed(id: string) { if (this.rows.has(id)) await this.load(id); }

  /** The list is fresh only while control says so: a list nobody keeps up to date is an old list. */
  async poll() {
    const { rows: [f] } = await this.pool.query("select extract(epoch from now() - published_at) * 1000 as age from revocation_feed where published_at > '-infinity'");
    const { rows } = await this.pool.query(`select ${COLUMNS} from api_key where changed_at > now() - interval '10 seconds'`);
    for (const r of rows) if (this.rows.has(r.id)) this.put(r);
    if (f) this.listSeen = Date.now() - Number(f.age);
  }

  private async rowOf(id: string): Promise<Row> {
    const row = this.rows.get(id) ?? (await this.load(id).catch(() => { throw new Refused("UNAVAILABLE", "The keys cannot be read now."); }));
    if (!row) throw new Refused("UNAUTHENTICATED", "This key is not known.");
    if (row.revoked) throw new Refused("REVOKED", "This key was revoked.");
    return row;
  }

  async who(headers: { authorization?: string; "x-api-key"?: string | string[] }): Promise<Credential> {
    const raw = headers["x-api-key"], bearer = /^Bearer (\S+)$/i.exec(headers.authorization ?? "")?.[1];
    if (typeof raw === "string") return this.byKey(raw);
    if (bearer) return this.byToken(bearer);
    throw new Refused("UNAUTHENTICATED", "Send a key in x-api-key or a token in Authorization.");
  }

  private async byKey(raw: string): Promise<Credential> {
    const m = /^([a-z0-9]+\.[a-z0-9-]+)\.([\w-]{16,})$/.exec(raw);
    if (!m) throw new Refused("UNAUTHENTICATED", "This is not a key.");
    const row = await this.rowOf(m[1]!);
    if (!sameSecret(m[2]!, row.secretHash)) throw new Refused("UNAUTHENTICATED", "This key is not known.");
    // A narrowed key is narrow in every form: the old secret buys no more than the token does.
    return this.credential(row, row.state === "narrowed" ? row.grants : everything, "key");
  }

  private async byToken(token: string): Promise<Credential> {
    let claims;
    try {
      const { kid } = decodeProtectedHeader(token);
      ({ payload: claims } = await jwtVerify(token, await this.signingKey(kid ?? ""), { issuer: ISSUER, audience: AUDIENCE, algorithms: ["ES256"], typ: "at+jwt", requiredClaims: ["exp", "sub", "epoch"] }));
    } catch (e) {
      if (e instanceof Refused) throw e;
      if (e instanceof errors.JWTExpired) throw new Refused("TOKEN_EXPIRED", "This token has ended.");
      throw new Refused("UNAUTHENTICATED", "This token is not valid here.");
    }
    let row = await this.rowOf(claims.sub!);
    if (row.epoch !== claims.epoch) row = (await this.load(row.id)) ?? row;
    if (row.revoked) throw new Refused("REVOKED", "This key was revoked.");
    if (row.epoch !== claims.epoch) throw new Refused("TOKEN_OUTDATED", "The permissions of this key have changed. Get a new token.");
    return this.credential(row, fromDetails(claims.authorization_details), "token");
  }

  private async signingKey(kid: string) {
    const have = this.jwks.get(kid);
    if (have) return have;
    const { rows: [r] } = await this.pool.query("select jwk from signing_key where kid = $1", [kid]);
    if (!r) throw new Refused("UNAUTHENTICATED", "This token has an unknown signer.");
    const key = await importJWK(r.jwk as JWK, "ES256");
    this.jwks.set(kid, key);
    return key;
  }

  private credential(row: Row, grants: Grant[], via: "key" | "token"): Credential {
    const watched = row.state === "watching" || row.state === "went back";
    return { org: row.org, keyId: row.id, keyName: row.name, grants, shadow: watched ? row.grants : null, held: row.grants, epoch: row.epoch, state: row.state, via, practice: row.practice };
  }
}
