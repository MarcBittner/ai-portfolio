import { verify } from "./jwt.js";

export function createGraph() {
  const messages = [];
  const items = [];
  let seq = 0;
  const id = (p) => `${p}-${String(++seq).padStart(4, "0")}`;

  function authorize(req, scope) {
    const m = /^Bearer (.+)$/.exec(req.headers.authorization || "");
    if (!m) return { status: 401, body: err("InvalidAuthenticationToken", "Access token is empty.") };
    const v = verify(m[1]);
    if (!v.ok) return { status: 401, body: err("InvalidAuthenticationToken", v.reason) };
    if (!String(v.claims.scp || "").split(" ").includes(scope)) {
      return { status: 403, body: err("Authorization_RequestDenied", `Insufficient privileges: ${scope} required.`) };
    }
    return { claims: v.claims };
  }
  const err = (code, message) => ({ error: { code, message } });

  function handle(req, path, body) {
    let m;
    if ((m = /^\/graph\/v1\.0\/teams\/([\w-]+)\/channels\/([\w-]+)\/messages$/.exec(path)) && req.method === "POST") {
      const a = authorize(req, "ChatMessage.Send");
      if (a.status) return a;
      if (!body?.body?.content) return { status: 400, body: err("BadRequest", "body.content is required.") };
      const msg = { id: id("msg"), teamId: m[1], channelId: m[2], createdBy: a.claims.azp, body: body.body, card: body.card || null, createdAt: new Date().toISOString() };
      messages.push(msg);
      return { status: 201, body: msg, event: "message" };
    }
    if ((m = /^\/graph\/v1\.0\/sites\/([\w-]+)\/lists\/([\w-]+)\/items$/.exec(path)) && req.method === "POST") {
      const a = authorize(req, "Sites.ReadWrite.All");
      if (a.status) return a;
      if (!body?.fields || typeof body.fields !== "object") return { status: 400, body: err("BadRequest", "fields is required.") };
      const item = { id: id("item"), siteId: m[1], listId: m[2], fields: body.fields, createdBy: a.claims.azp };
      items.push(item);
      return { status: 201, body: item, event: "item" };
    }
    return { status: 404, body: err("ResourceNotFound", "Unknown Graph resource.") };
  }

  return { handle, messages, items, reset() { messages.length = 0; items.length = 0; } };
}
