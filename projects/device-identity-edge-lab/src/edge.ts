import { createHmac } from "node:crypto";

export const EDGE_PLATFORMS = ["cloudflare", "lambda-edge", "fastly", "nginx"] as const;
export type EdgePlatform = (typeof EDGE_PLATFORMS)[number];

const ORIGIN = "https://sdk-ingest.example-vendor.net";

/** Per-customer path segment: stable for a customer and secret, not guessable, not shared by customers. */
export function customerToken(customerId: string, secret: string): string {
  return createHmac("sha256", secret).update(`edge-path:${customerId}`).digest("base64url").slice(0, 12).toLowerCase().replace(/[^a-z0-9]/g, "x");
}

export function isCustomerId(s: string): boolean {
  return /^[a-z0-9][a-z0-9-]{1,40}$/.test(s);
}

export interface Route {
  kind: "sdk" | "identify" | "event";
  upstream: string;
}

/** Maps a public first-party path to the vendor upstream; null when the token is not this customer's. */
export function routeFor(pathname: string, customerId: string, secret: string): Route | null {
  const token = customerToken(customerId, secret);
  const m = new RegExp(`^/p/${token}/(sdk\\.js|identify|e)$`).exec(pathname);
  if (!m) return null;
  if (m[1] === "sdk.js") return { kind: "sdk", upstream: `${ORIGIN}/v1/sdk.js` };
  if (m[1] === "identify") return { kind: "identify", upstream: `${ORIGIN}/v1/identify` };
  return { kind: "event", upstream: `${ORIGIN}/v1/events` };
}

export function edgeConfig(platform: EdgePlatform, customerId: string, secret: string): string {
  const t = customerToken(customerId, secret);
  const base = `/p/${t}`;
  switch (platform) {
    case "cloudflare":
      return `export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const map = { "${base}/sdk.js": "/v1/sdk.js", "${base}/identify": "/v1/identify", "${base}/e": "/v1/events" };
    const upstreamPath = map[url.pathname];
    if (!upstreamPath) return fetch(request);
    const headers = new Headers(request.headers);
    headers.set("x-forwarded-for", request.headers.get("cf-connecting-ip") ?? "");
    headers.set("x-customer", "${customerId}");
    const res = await fetch("${ORIGIN}" + upstreamPath, { method: request.method, headers, body: request.body });
    const out = new Response(res.body, res);
    const cookie = out.headers.get("set-cookie");
    if (cookie) out.headers.set("set-cookie", cookie.replace(/;\\s*Domain=[^;]+/i, ""));
    return out;
  },
};`;
    case "lambda-edge":
      return `exports.handler = async (event) => {
  const req = event.Records[0].cf.request;
  const map = { "${base}/sdk.js": "/v1/sdk.js", "${base}/identify": "/v1/identify", "${base}/e": "/v1/events" };
  const target = map[req.uri];
  if (!target) return req;
  req.uri = target;
  req.origin = { custom: { domainName: "${new URL(ORIGIN).host}", port: 443, protocol: "https", path: "", sslProtocols: ["TLSv1.2"], readTimeout: 5, keepaliveTimeout: 5, customHeaders: {} } };
  req.headers.host = [{ key: "Host", value: "${new URL(ORIGIN).host}" }];
  req.headers["x-customer"] = [{ key: "X-Customer", value: "${customerId}" }];
  return req;
};`;
    case "fastly":
      return `sub vcl_recv {
  if (req.url.path == "${base}/sdk.js") { set req.url = "/v1/sdk.js"; set req.backend = F_sdk_ingest; }
  else if (req.url.path == "${base}/identify") { set req.url = "/v1/identify"; set req.backend = F_sdk_ingest; }
  else if (req.url.path == "${base}/e") { set req.url = "/v1/events"; set req.backend = F_sdk_ingest; }
  else { return(pass); }
  set req.http.Host = "${new URL(ORIGIN).host}";
  set req.http.X-Customer = "${customerId}";
}
sub vcl_deliver {
  set resp.http.Set-Cookie = regsub(resp.http.Set-Cookie, "; Domain=[^;]+", "");
}`;
    case "nginx":
      return `location = ${base}/sdk.js   { proxy_pass ${ORIGIN}/v1/sdk.js;    include snippets/sdk-proxy.conf; }
location = ${base}/identify { proxy_pass ${ORIGIN}/v1/identify; include snippets/sdk-proxy.conf; }
location = ${base}/e        { proxy_pass ${ORIGIN}/v1/events;   include snippets/sdk-proxy.conf; }

# snippets/sdk-proxy.conf
proxy_set_header Host ${new URL(ORIGIN).host};
proxy_set_header X-Forwarded-For $remote_addr;
proxy_set_header X-Customer ${customerId};
proxy_ssl_server_name on;
proxy_cookie_domain ~.* "";`;
  }
}

export interface IdentifyResult {
  id: string;
  isNew: boolean;
  setCookie: string;
}

export function parseCookie(header: string | undefined, name: string): string | null {
  if (!header) return null;
  for (const part of header.split(";")) {
    const [k, ...v] = part.trim().split("=");
    if (k === name) return v.join("=");
  }
  return null;
}

/** First-party identify: reuse a valid id from the cookie, otherwise mint one. The cookie has no Domain so it stays on the customer's host. */
export function identify(cookieHeader: string | undefined, hint: string | null, mode: "first-party" | "chips", mint: () => string): IdentifyResult {
  const valid = (s: string | null): s is string => !!s && /^did_[a-z0-9]{16,32}$/.test(s);
  const fromCookie = parseCookie(cookieHeader, "_did");
  const id = valid(fromCookie) ? fromCookie : valid(hint) ? hint : mint();
  const isNew = id !== fromCookie;
  const attrs = ["Path=/", "Max-Age=34560000", "Secure", mode === "chips" ? "SameSite=None" : "SameSite=Lax"];
  if (mode === "chips") attrs.push("Partitioned");
  return { id, isNew, setCookie: `_did=${id}; ${attrs.join("; ")}` };
}
