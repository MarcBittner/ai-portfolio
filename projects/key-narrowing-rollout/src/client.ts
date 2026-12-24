import { DETAIL } from "./tokens.ts";

export interface Reply { status: number; body: { data?: any; errors?: { message: string; path?: (string | number)[]; extensions?: Record<string, any> }[] }; via: "key" | "token"; keyState: string | null }

/** What a pipeline needs: send the key; once the key is narrowed, buy a token with it; when a token is out of date, get another. */
export class PlatformClient {
  token: string | null = null;
  private turn = 0;
  private o: { gateways: string[]; tokenUrl: string; keyId: string; secret: string; agent: string };
  constructor(o: PlatformClient["o"]) { this.o = o; }

  async getToken(): Promise<string | null> {
    const r = await fetch(this.o.tokenUrl, {
      method: "POST", signal: AbortSignal.timeout(5000),
      headers: { authorization: `Basic ${Buffer.from(`${encodeURIComponent(this.o.keyId)}:${encodeURIComponent(this.o.secret)}`).toString("base64")}`, "content-type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({ grant_type: "client_credentials", authorization_details: JSON.stringify([{ type: DETAIL }]) }),
    }).catch(() => null);
    return r?.ok ? ((await r.json()) as { access_token: string }).access_token : null;
  }

  private async once(url: string, op: { query: string; variables?: Record<string, unknown> }): Promise<Reply> {
    const via = this.token ? "token" : "key";
    const r = await fetch(`${url}/graphql`, {
      method: "POST", signal: AbortSignal.timeout(8000),
      headers: { "content-type": "application/json", "user-agent": this.o.agent, ...(this.token ? { authorization: `Bearer ${this.token}` } : { "x-api-key": `${this.o.keyId}.${this.o.secret}` }) },
      body: JSON.stringify(op),
    });
    return { status: r.status, body: (await r.json()) as Reply["body"], via, keyState: r.headers.get("x-key-state") };
  }

  async send(op: { query: string; variables?: Record<string, unknown> }): Promise<Reply> {
    const url = this.o.gateways[this.turn++ % this.o.gateways.length]!;
    let r = await this.once(url, op);
    const code = r.body.errors?.[0]?.extensions?.code;
    if (this.token && (code === "TOKEN_OUTDATED" || code === "TOKEN_EXPIRED")) {
      // Refused at the door: nothing of the operation has run, so sending it again is safe.
      this.token = null;
      r = await this.once(url, op);
    }
    if (r.keyState === "narrowed") this.token ??= await this.getToken();
    else this.token = null;
    return r;
  }
}
