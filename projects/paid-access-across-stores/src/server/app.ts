import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { readFile } from "node:fs/promises";
import { extname, join, resolve as resolvePath, sep } from "node:path";
import { CURRENT_RULES, resolve, type BillingEvent, type Rules } from "../shared/entitlement";
import { CUSTOMERS, TODAY } from "../shared/data";
import { legacyPlan, SURFACES, type Surface } from "../shared/legacy";
import { releaseCheck } from "../shared/release";

export type Delivery = "as_received" | "duplicated" | "reversed";

export function deliver(events: BillingEvent[], how: Delivery): BillingEvent[] {
  if (how === "duplicated") return [...events, ...events];
  if (how === "reversed") return [...events].reverse();
  return events;
}

export function customerView(id: string, how: Delivery) {
  const c = CUSTOMERS.find((x) => x.id === id);
  if (!c) return null;
  const events = deliver(c.events, how);
  const entitlement = resolve(events, TODAY);
  return {
    id: c.id,
    story: c.story,
    opensOn: c.opensOn,
    today: TODAY,
    events,
    entitlement,
    surfaces: (Object.keys(SURFACES) as Surface[]).map((s) => ({
      surface: SURFACES[s],
      before: legacyPlan(events, s, TODAY),
      after: entitlement.plan,
    })),
  };
}

function parseRules(q: URLSearchParams): Rules {
  const grace = Number(q.get("graceDays") ?? CURRENT_RULES.graceDays);
  return {
    graceDays: Number.isInteger(grace) && grace >= 0 && grace <= 60 ? grace : CURRENT_RULES.graceDays,
    honorDeviceBundle: q.get("honorDeviceBundle") !== "false",
    keepPaidTimeAfterCancel: q.get("keepPaidTimeAfterCancel") !== "false",
  };
}

const TYPES: Record<string, string> = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css" };

function json(res: ServerResponse, status: number, body: unknown) {
  res.writeHead(status, { "content-type": "application/json" }).end(JSON.stringify(body));
}

export function app(webDir: string) {
  const root = resolvePath(webDir);
  return createServer(async (req: IncomingMessage, res: ServerResponse) => {
    const url = new URL(req.url ?? "/", "http://local");
    if (url.pathname === "/health") return json(res, 200, { ok: true });
    if (url.pathname === "/api/customers")
      return json(res, 200, CUSTOMERS.slice(0, 5).map(({ id, story }) => ({ id, story })));
    if (url.pathname.startsWith("/api/customers/")) {
      const how = url.searchParams.get("delivery");
      const view = customerView(url.pathname.slice("/api/customers/".length), how === "duplicated" || how === "reversed" ? how : "as_received");
      return view ? json(res, 200, view) : json(res, 404, { error: "unknown customer" });
    }
    if (url.pathname === "/api/release-check")
      return json(res, 200, releaseCheck(CUSTOMERS, parseRules(url.searchParams), TODAY));
    const file = resolvePath(join(root, url.pathname === "/" ? "index.html" : url.pathname));
    if (!file.startsWith(root + sep)) return json(res, 404, { error: "not found" });
    try {
      const body = await readFile(file);
      res.writeHead(200, { "content-type": TYPES[extname(file)] ?? "application/octet-stream" }).end(body);
    } catch {
      json(res, 404, { error: "not found" });
    }
  });
}
