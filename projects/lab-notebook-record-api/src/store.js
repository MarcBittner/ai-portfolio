import { AuditLog } from "./audit.js";

export class HttpError extends Error {
  constructor(status, code, message) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

const MAX_TITLE = 120;
const MAX_BODY = 20000;

export class Lab {
  constructor() {
    this.entries = new Map();
    this.order = [];
    this.audit = new AuditLog();
    this.nextId = 1;
  }

  create(user, { title, body }) {
    if (typeof title !== "string" || !title.trim() || title.length > MAX_TITLE) throw new HttpError(422, "bad_title", `title is required, up to ${MAX_TITLE} characters`);
    if (typeof body !== "string" || body.length > MAX_BODY) throw new HttpError(422, "bad_body", `body must be text up to ${MAX_BODY} characters`);
    const id = `E-${String(this.nextId++).padStart(5, "0")}`;
    const entry = { id, title: title.trim(), body, author: user, version: 1, signedBy: null, revisions: [{ version: 1, body, by: user }] };
    this.entries.set(id, entry);
    this.order.push(id);
    this.audit.append(user, "create", id, { version: 1 });
    return entry;
  }

  get(id) {
    const entry = this.entries.get(id);
    if (!entry) throw new HttpError(404, "not_found", "no such entry in this lab");
    return entry;
  }

  revise(user, id, ifMatch, body) {
    const entry = this.get(id);
    if (typeof body !== "string" || body.length > MAX_BODY) throw new HttpError(422, "bad_body", `body must be text up to ${MAX_BODY} characters`);
    if (entry.signedBy) throw new HttpError(423, "signed", "a witnessed entry is locked; add a new entry instead");
    if (ifMatch === undefined) throw new HttpError(428, "if_match_required", "send If-Match with the version you read");
    if (Number(ifMatch) !== entry.version) throw new HttpError(409, "stale_version", `entry is at version ${entry.version}, you edited ${ifMatch}`);
    entry.version += 1;
    entry.body = body;
    entry.revisions.push({ version: entry.version, body, by: user });
    this.audit.append(user, "revise", id, { version: entry.version });
    return entry;
  }

  sign(user, id) {
    const entry = this.get(id);
    if (entry.signedBy) throw new HttpError(409, "already_signed", "entry is already witnessed");
    if (entry.author === user) throw new HttpError(403, "self_witness", "a witness must be someone other than the author");
    entry.signedBy = user;
    this.audit.append(user, "sign", id, { version: entry.version });
    return entry;
  }

  page(limit, cursor) {
    const start = cursor ? this.order.indexOf(cursor) + 1 : 0;
    if (cursor && start === 0) throw new HttpError(400, "bad_cursor", "unknown cursor");
    const ids = this.order.slice(start, start + limit);
    const next = start + limit < this.order.length ? ids[ids.length - 1] : null;
    return { items: ids.map((id) => summary(this.entries.get(id))), next };
  }
}

export function summary(e) {
  return { id: e.id, title: e.title, author: e.author, version: e.version, signedBy: e.signedBy };
}
