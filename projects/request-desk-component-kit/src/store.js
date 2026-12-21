export const STATUSES = ["new", "in_review", "approved", "rejected", "done"];
export const PRIORITIES = ["low", "normal", "urgent"];

const TRANSITIONS = {
  new: ["in_review", "rejected"],
  in_review: ["approved", "rejected"],
  approved: ["done"],
  rejected: [],
  done: [],
};

export function createStore() {
  let seq = 0;
  const items = new Map();
  const keys = new Map();

  const add = (r, now = Date.now()) => {
    const id = `RQ-${String(++seq).padStart(3, "0")}`;
    const item = { id, status: "new", priority: "normal", needsSecurity: false, history: [], ...r, createdAt: now };
    item.history.push({ at: now, event: "created", by: r.requester });
    items.set(id, item);
    return item;
  };

  const seed = [
    { title: "Export screen is slow on large accounts", detail: "Export times out above 20k rows.", requester: "ana", priority: "urgent" },
    { title: "Add SSO group mapping to the admin page", detail: "Map identity-provider groups to desk roles.", requester: "ana", needsSecurity: true },
    { title: "Reusable date-range picker", detail: "Three screens each have their own copy.", requester: "raj", priority: "low" },
    { title: "Audit trail for status changes", detail: "Who moved a request, and when.", requester: "ana", needsSecurity: true },
  ];
  seed.forEach((s, i) => add(s, Date.UTC(2026, 11, 1 + i)));

  return {
    list({ status, q, page = 1, size = 10 } = {}) {
      let rows = [...items.values()];
      if (status) rows = rows.filter((r) => r.status === status);
      if (q) rows = rows.filter((r) => `${r.title} ${r.detail}`.toLowerCase().includes(q.toLowerCase()));
      rows.sort((a, b) => b.createdAt - a.createdAt || b.id.localeCompare(a.id));
      const total = rows.length;
      return { total, page, size, items: rows.slice((page - 1) * size, page * size) };
    },
    get: (id) => items.get(id) || null,
    create(input, user, idemKey, now = Date.now()) {
      if (idemKey && keys.has(`${user}:${idemKey}`)) return { item: items.get(keys.get(`${user}:${idemKey}`)), replay: true };
      const errors = validate(input);
      if (errors.length) return { errors };
      const item = add({ ...pick(input), requester: user }, now);
      if (idemKey) keys.set(`${user}:${idemKey}`, item.id);
      return { item, replay: false };
    },
    transition(id, to, actor, role, now = Date.now()) {
      const item = items.get(id);
      if (!item) return { status: 404, error: "no such request" };
      if (!STATUSES.includes(to)) return { status: 422, error: `status must be one of ${STATUSES.join(", ")}` };
      if (!TRANSITIONS[item.status].includes(to)) return { status: 409, error: `cannot move ${item.status} to ${to}` };
      if (role === "requester") return { status: 403, error: "requesters cannot change status" };
      if (to === "approved" && item.needsSecurity && role !== "security") return { status: 403, error: "security review required: only a security reviewer can approve" };
      item.history.push({ at: now, event: `${item.status} -> ${to}`, by: actor });
      item.status = to;
      return { item };
    },
  };
}

const pick = (i) => ({
  title: String(i.title).trim(),
  detail: String(i.detail ?? "").trim(),
  priority: i.priority || "normal",
  needsSecurity: Boolean(i.needsSecurity),
});

export function validate(i) {
  const e = [];
  if (!i || typeof i !== "object") return ["body must be a JSON object"];
  if (typeof i.title !== "string" || i.title.trim().length < 5) e.push("title: at least 5 characters");
  else if (i.title.length > 120) e.push("title: at most 120 characters");
  if (i.detail != null && (typeof i.detail !== "string" || i.detail.length > 1000)) e.push("detail: text up to 1000 characters");
  if (i.priority != null && !PRIORITIES.includes(i.priority)) e.push(`priority: one of ${PRIORITIES.join(", ")}`);
  return e;
}
