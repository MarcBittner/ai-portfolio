import { gzipSync } from "node:zlib";
import sansUrl from "@fontsource-variable/instrument-sans/files/instrument-sans-latin-wght-normal.woff2?inline";
import serifUrl from "@fontsource/instrument-serif/files/instrument-serif-latin-400-normal.woff2?inline";
import { type Context, Hono } from "hono";
import { bodyLimit } from "hono/body-limit";
import { compress } from "hono/compress";
import { z } from "zod";
import { MAX_BRIEF, readBrief } from "../shared/brief";
import { LOOKS, SYSTEMS } from "../shared/types";
import { writeCopy } from "./copy";
import { type Desk, Refused } from "./engine";
import { isOutcome, launchPage, saidPage, type Typed } from "./Page";
import css from "./page.css?inline";

const font = (url: string): Buffer => Buffer.from(url.slice(url.indexOf(",") + 1), "base64");
const serif = font(serifUrl);
const sans = font(sansUrl);
const FILES: Record<string, [Buffer, string]> = {
  "serif.woff2": [serif, "font/woff2"], "sans.woff2": [sans, "font/woff2"], "page.css": [Buffer.from(css), "text/css; charset=utf-8"],
};
const PAGE_HEADERS = {
  "Content-Security-Policy": "default-src 'none'; style-src 'self'; font-src 'self'; img-src 'self' data:; form-action 'self'; base-uri 'none'; frame-ancestors 'self'",
  "Referrer-Policy": "no-referrer", "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store",
};

const Email = z.string().trim().max(120).regex(/^[^\s@<>"',;]+@[^\s@<>"',;]+\.[a-z]{2,}$/i);
const Form = z.object({
  key: z.string().regex(/^[\w-]{8,64}$/), name: z.string().trim().min(1).max(80), email: Email,
  phone: z.string().trim().max(24).regex(/^\+?[\d ()./-]{6,}$/).or(z.literal("")), card: z.enum(["works", "declined", "closes"]),
});
const Decisions = z.object({
  units: z.number().int().min(1).max(1_000_000).optional(), ship: z.string().regex(/^20\d\d-(0[1-9]|1[0-2])$/).optional(),
  charge: z.enum(["now", "ship"]).optional(), phone: z.enum(["no", "optional"]).optional(),
}).strict();

export function weight(html: string): { files: number; bytes: number } {
  return { files: 4, bytes: gzipSync(html).length + gzipSync(css).length + serif.length + sans.length };
}

export function app(desk: Desk): Hono {
  const web = new Hono();
  web.use("*", compress());
  web.use("*", bodyLimit({ maxSize: 20_000, onError: (c) => c.json({ detail: "That is too much text." }, 413) }));
  web.onError((e, c) => {
    if (e instanceof Refused) return c.json({ detail: e.message }, 409);
    if (e instanceof z.ZodError) return c.json({ detail: `${e.issues[0]?.path.join(".") || "The request"} is not valid.` }, 422);
    if (e instanceof SyntaxError) return c.json({ detail: "The request is not valid JSON." }, 422);
    console.error(e);
    return c.json({ detail: "The server could not do this. Try again." }, 500);
  });
  web.get("/health", (c) => c.json({ status: "ok" }));

  // --- The public page: plain HTML, one form, no script ---
  const page = (c: Context, html: string, status: 200 | 404 | 422 = 200) =>
    // The answer to a form with a mistake may stay in this browser, or its back button ends on an error of the browser.
    c.html(html, status, status === 422 ? { ...PAGE_HEADERS, "Cache-Control": "private, no-cache" } : PAGE_HEADERS);
  web.get("/page/:file", (c) => {
    const f = Object.hasOwn(FILES, c.req.param("file")) ? FILES[c.req.param("file")] : undefined;
    if (!f) return c.notFound();
    return c.body(new Uint8Array(f[0]), 200, { "Content-Type": f[1], "Cache-Control": f[1].startsWith("font") ? "public, max-age=604800" : "no-cache" });
  });
  const missing = "<!doctype html><title>No such page</title><p>There is no such page. The demo may have been restarted. <a href=\"/\">Open the desk</a></p>";
  web.get("/p/:slug", (c) => {
    const p = desk.page(c.req.param("slug"));
    return p ? page(c, launchPage(p)) : page(c, missing, 404);
  });
  web.post("/p/:slug", async (c) => {
    const slug = c.req.param("slug");
    const p = desk.page(slug);
    if (!p) return page(c, missing, 404);
    const b = await c.req.parseBody();
    const text = (k: string) => (typeof b[k] === "string" ? b[k] : "");
    const typed: Typed = { key: text("key"), name: text("name"), email: text("email"), phone: text("phone"), card: text("card") || "works", optIn: b.optIn !== undefined };
    const ok = Form.safeParse(typed);
    if (!ok.success) {
      const at = String(ok.error.issues[0]?.path[0]);
      const say: Record<string, string> = { name: "Please type a name.", email: "This email address does not look right.", phone: "This phone number does not look right. You can leave it empty." };
      return page(c, launchPage(p, { ...typed, key: ok.error.issues.some((i) => i.path[0] === "key") ? crypto.randomUUID() : typed.key }, say[at] ?? "Something in the form is not right. Please try again."), 422);
    }
    const { outcome } = desk.order(slug, { ...ok.data, optIn: typed.optIn });
    return c.redirect(`/p/${slug}/${outcome.replace(" ", "-")}`, 303);
  });
  web.get("/p/:slug/:outcome", (c) => {
    const p = desk.page(c.req.param("slug"));
    const o = c.req.param("outcome").replace("-", " ");
    return p && isOutcome(o) ? page(c, saidPage(p, o)) : page(c, missing, 404);
  });

  // --- The desk ---
  const ws = (c: Context): string => {
    const id = z.string().uuid().safeParse(c.req.header("x-desk"));
    if (!id.success) throw new Refused("This browser has no desk. Reload the page.");
    desk.open(id.data);
    return id.data;
  };
  const answer = (c: Context, id: string, more: object = {}) => {
    const html = launchPage(desk.preview(id));
    return c.json({ ...desk.state(id), page: { html, ...weight(html) }, ...more }, 200, { "Cache-Control": "no-store" });
  };
  const text = (max: number) => z.string().max(max);
  web.get("/api/desk", (c) => answer(c, ws(c)));
  web.post("/api/brief", async (c) => {
    const id = ws(c);
    desk.setBrief(id, z.object({ brief: text(MAX_BRIEF) }).parse(await c.req.json()).brief);
    return answer(c, id);
  });
  web.post("/api/copy", async (c) => {
    const id = ws(c);
    const { brief } = desk.state(id).idea;
    const copy = await writeCopy(readBrief(brief, new Date()));
    desk.setCopy(id, brief, copy);
    return answer(c, id);
  });
  web.post("/api/decide", async (c) => {
    const id = ws(c);
    desk.decide(id, Decisions.parse(await c.req.json()));
    return answer(c, id);
  });
  web.post("/api/reopen", async (c) => {
    const id = ws(c);
    desk.clearDecision(id, z.object({ which: z.enum(["units", "ship", "charge", "phone"]) }).parse(await c.req.json()).which);
    return answer(c, id);
  });
  web.post("/api/look", async (c) => {
    const id = ws(c);
    desk.setLook(id, z.object({ look: z.enum(LOOKS as [string, ...string[]]) }).parse(await c.req.json()).look as (typeof LOOKS)[number]);
    return answer(c, id);
  });
  web.post("/api/live", (c) => {
    const id = ws(c);
    desk.goLive(id);
    return answer(c, id);
  });
  web.post("/api/buyers", (c) => {
    const id = ws(c);
    const traffic = desk.traffic(id);
    return answer(c, id, { traffic });
  });
  web.post("/api/switch", async (c) => {
    const id = ws(c);
    const d = z.object({ system: z.enum(SYSTEMS as [string, ...string[]]), down: z.boolean() }).parse(await c.req.json());
    desk.setDown(id, d.system as (typeof SYSTEMS)[number], d.down);
    return answer(c, id);
  });
  web.post("/api/drop", async (c) => {
    const id = ws(c);
    desk.drop(id, z.object({ note: text(300) }).parse(await c.req.json()).note);
    return answer(c, id);
  });
  web.post("/api/settle", async (c) => {
    const id = ws(c);
    const d = z.object({ order: z.number().int(), reference: text(80) }).parse(await c.req.json());
    desk.settle(id, d.order, d.reference);
    return answer(c, id);
  });
  web.post("/api/next", (c) => {
    const id = ws(c);
    desk.next(id);
    return answer(c, id);
  });
  web.post("/api/reset", (c) => {
    const id = ws(c);
    desk.reset(id);
    return answer(c, id);
  });
  return web;
}
