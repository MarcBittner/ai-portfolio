import { createReadStream, existsSync, statSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { extname, join, normalize } from "node:path";
import { graphql, parse, type DocumentNode, Kind } from "graphql";
import { root, schema } from "./schema.js";
import type { CareService } from "./service.js";

const TYPES: Record<string, string> = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml" };
const MAX_BODY = 6_000;

export interface Deps {
  service: CareService;
  reset: () => Promise<void>;
  ready: () => boolean;
  webDir: string;
}

function send(res: ServerResponse, status: number, body: unknown) {
  res.writeHead(status, { "content-type": "application/json", "cache-control": "no-store" });
  res.end(JSON.stringify(body));
}

async function read(req: IncomingMessage): Promise<string> {
  let text = "";
  for await (const chunk of req) {
    text += chunk;
    if (text.length > MAX_BODY) throw new Error("too large");
  }
  return text;
}

/** One top-level field per request, so aliases cannot multiply database work. */
export function singleField(doc: DocumentNode): boolean {
  if (doc.definitions.length !== 1) return false;
  const d = doc.definitions[0];
  return d.kind === Kind.OPERATION_DEFINITION && d.selectionSet.selections.length === 1 && d.selectionSet.selections[0].kind === Kind.FIELD;
}

export function createApp({ service, reset, ready, webDir }: Deps) {
  const rootValue = root(service, reset);
  return createServer(async (req, res) => {
    const path = new URL(req.url ?? "/", "http://x").pathname;
    try {
      if (path === "/health") return send(res, ready() ? 200 : 503, { status: ready() ? "ok" : "starting" });
      if (path === "/graphql") {
        if (req.method !== "POST") return send(res, 405, { errors: [{ message: "POST only" }] });
        if (!ready()) return send(res, 503, { errors: [{ message: "The database is still starting. Try again in a few seconds." }] });
        let query: string, variables: Record<string, unknown>, doc: DocumentNode;
        try {
          ({ query, variables } = JSON.parse(await read(req)));
          doc = parse(query);
        } catch {
          return send(res, 400, { errors: [{ message: "Send a small JSON body with a GraphQL query." }] });
        }
        if (!singleField(doc)) return send(res, 400, { errors: [{ message: "One field per request." }] });
        return send(res, 200, await graphql({ schema, source: query, rootValue, variableValues: variables }));
      }
      const wanted = join(webDir, normalize(path));
      const file = wanted.startsWith(webDir) && existsSync(wanted) && statSync(wanted).isFile() ? wanted : join(webDir, "index.html");
      res.writeHead(200, { "content-type": TYPES[extname(file)] ?? "application/octet-stream" });
      createReadStream(file).pipe(res);
    } catch (error) {
      console.error(error);
      send(res, 500, { errors: [{ message: "Something went wrong on the server." }] });
    }
  });
}
