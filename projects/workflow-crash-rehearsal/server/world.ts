import { createServer, type IncomingMessage, type Server, type ServerResponse } from "node:http";
import type { AddressInfo } from "node:net";
import { type Changes, type Entry, FIELDS, type Listing, type Scenario, type Step, type Work } from "./types.js";

/** Everything outside the worker, for one run: the systems it calls, and the one fault that is let loose on it. */
export class Outside {
  listing: Listing;
  version = 1;
  posts: { key: string; text: string }[] = [];
  proofs: { id: string; reference: string }[] = [];
  emails: string[] = [];
  reviews: { id: string; approved: boolean; sentBack: boolean }[] = [];
  log: Entry[] = [];
  edited: Partial<Listing> = {};
  private began = performance.now();
  private fired = false;

  constructor(
    readonly work: Work,
    readonly scenario: Scenario | null,
    readonly kill: () => void,
  ) {
    this.listing = { ...work.listing };
  }

  say(who: Entry["who"], text: string): void {
    this.log.push({ at: Math.round(performance.now() - this.began), who, text });
  }

  /** Runs one call to a system, with the fault if this is its moment. */
  private at(step: Step, res: ServerResponse, what: string, act: () => { status?: number; body: unknown }): void {
    const fault = !this.fired && this.scenario?.step === step ? this.scenario.fault : null;
    if (fault) this.fired = true;
    if (fault === "kill-before") {
      this.say("fault", `Worker killed before this: ${what}`);
      return this.kill();
    }
    if (fault === "refused") {
      this.say("fault", `Refused with 503: ${what}`);
      return reply(res, 503, { error: "busy" });
    }
    const { status = 200, body } = act();
    this.say("outside", status === 200 ? what : `Turned down, the record has a newer version: ${what}`);
    if (fault === "kill-after") {
      this.say("fault", "Worker killed before it could write this down");
      return this.kill();
    }
    if (fault === "lost") {
      this.say("fault", "The answer is lost on the way back");
      return;
    }
    reply(res, status, body);
  }

  private model(res: ServerResponse): void {
    const { scenario, work } = this;
    const answer = JSON.stringify(work.changes);
    if (scenario?.step === "read" && scenario.fault !== "kill-after") {
      if (scenario.fault === "down") {
        this.say("fault", "The model is down");
        return reply(res, 503, {});
      }
      const bad = scenario.fault === "cut" ? answer.slice(0, Math.ceil(answer.length / 2)) : JSON.stringify(invent(work.changes));
      this.say("fault", scenario.fault === "cut" ? `The model's answer is cut off: ${bad}` : `The model answers with a value nobody wrote: ${bad}`);
      return reply(res, 200, { answer: bad });
    }
    return this.at("read", res, "Model reads the message", () => ({ body: { answer } }));
  }

  async handle(req: IncomingMessage, res: ServerResponse, path: string, query: URLSearchParams): Promise<void> {
    const body = req.method === "GET" ? {} : await json(req);
    const route = `${req.method} ${path}`;
    if (route === "POST /notes") {
      this.say("worker", String(body.text));
      return reply(res, 200, {});
    }
    if (route === "POST /model") return this.model(res);
    if (route === "GET /record") return reply(res, 200, { version: this.version, listing: this.listing });
    if (route === "POST /reviews") {
      const id = `review-${this.reviews.length + 1}`;
      // An editor who is told that no model read the message compares it with the changes.
      const sentBack = Boolean(body.byRule) && !same(body.changes as Changes, this.work.changes);
      this.reviews.push({ id, approved: false, sentBack });
      this.say("outside", `Editor is asked to approve ${body.byRule ? "a reading by rule " : ""}(record version ${String(body.version)})`);
      return reply(res, 200, { id });
    }
    if (path.startsWith("/reviews/")) return this.review(res, path.slice(9));
    if (route === "PUT /record")
      return this.at("record", res, "Business record updated", () => {
        const match = req.headers["if-match"];
        if (match !== undefined && match !== String(this.version)) return { status: 412, body: {} };
        this.listing = body.listing as Listing;
        this.version++;
        return { body: { version: this.version, listing: this.listing } };
      });
    if (route === "POST /posts")
      return this.at("post", res, "Post on the map listing", () => {
        const key = String(req.headers["idempotency-key"] ?? "");
        if (this.posts.some((p) => p.key === key)) this.say("outside", "Map service knows this key and does not post again");
        else this.posts.push({ key, text: String(body.text) });
        return { body: { ok: true } };
      });
    if (route === "POST /proofs")
      return this.at("proof", res, "Print proof ordered", () => {
        const proof = { id: `proof-${this.proofs.length + 1}`, reference: String(body.reference) };
        this.proofs.push(proof);
        return { body: proof };
      });
    if (route === "GET /proofs") return reply(res, 200, this.proofs.filter((p) => p.reference === query.get("reference")));
    if (route === "POST /emails")
      return this.at("email", res, "Email sent to the customer", () => {
        this.emails.push(String(body.text));
        return { body: { ok: true } };
      });
    reply(res, 404, {});
  }

  private review(res: ServerResponse, id: string): void {
    const review = this.reviews.find((r) => r.id === id);
    if (!review) return reply(res, 404, {});
    if (this.scenario?.step === "approve" && !this.fired) {
      this.fired = true;
      if (this.scenario.fault === "kill-before") {
        this.say("fault", "Worker killed while it waits for the editor");
        return this.kill();
      }
      // A colleague corrects a field that the request does not touch.
      const field = (["website", "hours", "phone", "offer"] as const).find((f) => !(f in this.work.changes)) ?? "name";
      this.edited = { [field]: field === "website" ? "www.corrected-by-a-colleague.example" : `${this.listing[field]} (corrected)` };
      this.listing = { ...this.listing, ...this.edited };
      this.version++;
      this.say("fault", `A colleague corrects the ${field} in the meantime`);
    }
    if (review.sentBack) {
      this.say("outside", "Editor sends it back: part of the message is missing");
      return reply(res, 200, { approved: false, sentBack: true });
    }
    if (!review.approved) this.say("outside", "Editor approves");
    review.approved = true;
    reply(res, 200, { approved: true });
  }
}

const same = (a: Changes, b: Changes) => FIELDS.every((f) => a[f] === b[f]);

/** A plausible wrong answer: one digit moved, or the text turned into something nobody wrote. */
export function invent(changes: Changes): Changes {
  const [field, value] = Object.entries(changes)[0] ?? ["phone", "555-0100"];
  const at = value.search(/\d(?=\D*$)/);
  const wrong = at >= 0 ? value.slice(0, at) + ((Number(value[at]) + 1) % 10) + value.slice(at + 1) : `${value} and more`;
  return { ...changes, [field]: wrong };
}

function reply(res: ServerResponse, status: number, body: unknown): void {
  if (res.destroyed) return;
  res.writeHead(status, { "content-type": "application/json" }).end(JSON.stringify(body));
}

async function json(req: IncomingMessage): Promise<Record<string, unknown>> {
  let text = "";
  for await (const part of req) text += part;
  return JSON.parse(text) as Record<string, unknown>;
}

/** One local port for all runs. The first part of the path names the run. */
export class World {
  private runs = new Map<string, Outside>();
  private server: Server = createServer((req, res) => {
    const url = new URL(req.url ?? "/", "http://world");
    const [, run = "", ...rest] = url.pathname.split("/");
    const outside = this.runs.get(run);
    if (!outside) return reply(res, 404, {});
    outside.handle(req, res, "/" + rest.join("/"), url.searchParams).catch(() => res.destroy());
  });

  async open(): Promise<void> {
    await new Promise<void>((r) => this.server.listen(0, "127.0.0.1", r));
  }
  add(run: string, outside: Outside): string {
    this.runs.set(run, outside);
    return `http://127.0.0.1:${(this.server.address() as AddressInfo).port}/${run}`;
  }
  remove(run: string): void {
    this.runs.delete(run);
  }
  close(): void {
    this.server.closeAllConnections();
    this.server.close();
  }
}
