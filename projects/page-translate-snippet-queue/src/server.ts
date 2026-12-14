import { readFileSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { cleanPhrase, isLang, LANGS, phraseId, validate } from "./phrases.ts";
import { ATTEMPTS, counts, enqueue, queue, reset } from "./queue.ts";
import { addPhrase, allPhrases, allTr, feed, getFaults, getTr, pushFeed, redis, setTr } from "./store.ts";

export const API_KEY = "demo-public-key";
const file = (name: string) => readFileSync(new URL(`../public/${name}`, import.meta.url));
const assets: Record<string, [string, () => Buffer]> = {
  "/": ["text/html; charset=utf-8", () => file("index.html")],
  "/site": ["text/html; charset=utf-8", () => file("site.html")],
  "/snippet.js": ["text/javascript; charset=utf-8", () => file("snippet.js")],
  "/app.js": ["text/javascript; charset=utf-8", () => file("app.js")],
};

const send = (res: ServerResponse, status: number, body: unknown) => {
  res.writeHead(status, { "content-type": "application/json", "x-content-type-options": "nosniff" });
  res.end(JSON.stringify(body));
};

async function body(req: IncomingMessage): Promise<any> {
  const chunks: Buffer[] = [];
  let size = 0;
  for await (const c of req) {
    size += c.length;
    if (size > 16_384) throw Object.assign(new Error("too large"), { status: 413 });
    chunks.push(c);
  }
  try {
    return JSON.parse(Buffer.concat(chunks).toString("utf8") || "{}") ?? {};
  } catch {
    return {};
  }
}

export async function status() {
  const phrases = await allPhrases();
  const langs: Record<string, Record<string, unknown>> = {};
  for (const l of Object.keys(LANGS)) langs[l] = await allTr(l as keyof typeof LANGS);
  return { phrases, langs, queue: await counts(), faults: await getFaults(), feed: await feed(), apiKey: API_KEY };
}

async function route(req: IncomingMessage, res: ServerResponse) {
  const url = new URL(req.url ?? "/", "http://x");
  const path = url.pathname;
  if (req.method === "GET" && path === "/health") return send(res, 200, { ok: true });
  if (req.method === "GET" && assets[path]) {
    res.writeHead(200, { "content-type": assets[path][0], "cache-control": "no-cache", "x-content-type-options": "nosniff" });
    return res.end(assets[path][1]());
  }
  if (!path.startsWith("/api/v1/")) return send(res, 404, { error: "not found" });
  if (req.headers["x-api-key"] !== API_KEY) return send(res, 401, { error: "missing or wrong x-api-key" });
  const api = path.slice(8);

  if (req.method === "GET" && api === "status") return send(res, 200, await status());

  if (req.method === "GET" && api === "translations") {
    const lang = url.searchParams.get("lang") ?? "";
    if (!isLang(lang)) return send(res, 400, { error: "lang must be es, de or fr" });
    const out: Record<string, string> = {};
    for (const [id, t] of Object.entries(await allTr(lang))) if (t.status !== "failed") out[id] = t.text;
    return send(res, 200, { lang, translations: out });
  }

  if (req.method === "POST" && api === "phrases") {
    const b = await body(req);
    const list = Array.isArray(b.phrases) ? b.phrases.slice(0, 100) : [];
    const ids: Record<string, string> = {};
    let added = 0;
    for (const p of list) {
      const text = cleanPhrase(p?.text);
      if (!text) continue;
      const id = phraseId(text);
      ids[text] = id;
      if (await addPhrase(id, text, String(p.page ?? "/").slice(0, 60))) added++;
    }
    if (added) await pushFeed(`#localization: SDK collected ${added} new phrase${added > 1 ? "s" : ""}`);
    return send(res, 200, { added, ids });
  }

  if (req.method === "POST" && api === "jobs") {
    const b = await body(req);
    if (!isLang(String(b.lang))) return send(res, 400, { error: "lang must be es, de or fr" });
    return send(res, 202, await enqueue(b.lang));
  }

  const edit = api.match(/^translations\/(es|de|fr)\/([0-9a-f]{10})$/);
  if (req.method === "PUT" && edit) {
    const lang = edit[1] as keyof typeof LANGS;
    const p = (await allPhrases()).find((x) => x.id === edit[2]);
    if (!p) return send(res, 404, { error: "unknown phrase" });
    const text = String((await body(req)).text ?? "");
    const v = validate(p.text, text);
    if (!v.ok) return send(res, 422, { error: v.reason });
    const prev = await getTr(lang, p.id);
    await setTr(lang, p.id, { text: text.trim(), provider: "human edit", status: "edited", attempts: prev?.attempts ?? 0 });
    return send(res, 200, { ok: true });
  }

  if (req.method === "POST" && api === "faults") {
    const b = await body(req);
    if (typeof b.slowFirstTry === "boolean") await redis.set("fault:slow", b.slowFirstTry ? "1" : "0");
    if (typeof b.dropsPlaceholders === "boolean") await redis.set("fault:ph", b.dropsPlaceholders ? "1" : "0");
    return send(res, 200, await getFaults());
  }

  if (req.method === "POST" && api === "reset") {
    await reset();
    return send(res, 200, { ok: true });
  }
  return send(res, 404, { error: "not found" });
}

export function createApp() {
  return createServer((req, res) => {
    route(req, res).catch((e: any) => send(res, e?.status ?? 500, { error: e?.status ? e.message : "server error" }));
  });
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const port = Number(process.env.PORT ?? 8080);
  createApp().listen(port, () => console.log(`listening on ${port} (queue ${queue.name}, ${ATTEMPTS} attempts)`));
}
