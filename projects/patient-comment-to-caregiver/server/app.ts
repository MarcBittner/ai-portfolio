import "reflect-metadata";
import {
  Body, Controller, Get, Headers, HttpCode, Inject, Injectable, Module, Param, Post, UnprocessableEntityException,
  type INestApplication, type OnApplicationShutdown,
} from "@nestjs/common";
import { NestFactory } from "@nestjs/core";
import type { NestExpressApplication } from "@nestjs/platform-express";
import { check } from "./check.js";
import { BadAnswer, hasModel, parseAnswer, propose } from "./model.js";
import { Store, type Decision } from "./store.js";

const UUID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/;
const ROLES = ["Nurse", "Nursing assistant", "Physical therapist", "Respiratory therapist"];
const wrong = (say: string) => new UnprocessableEntityException(say);

function text(v: unknown, what: string, max: number, empty = false): string {
  if (typeof v !== "string") throw wrong(`${what} is missing.`);
  const t = v.trim();
  if (!t && !empty) throw wrong(`${what} is empty.`);
  if (t.length > max) throw wrong(`${what} is longer than ${max} characters.`);
  return t;
}

function number(v: unknown): number {
  const n = Number(v);
  if (!Number.isSafeInteger(n) || n < 1) throw wrong("This number is not valid.");
  return n;
}

@Injectable()
class Db implements OnApplicationShutdown {
  constructor(@Inject("STORE") readonly store: Store) {}
  onApplicationShutdown() {
    return this.store.close();
  }
  async space(id: unknown): Promise<string> {
    if (typeof id !== "string" || !UUID.test(id)) throw wrong("The request does not say which visitor it is from. Load the page again.");
    await this.store.enter(id);
    return id;
  }
}

@Controller()
class Api {
  constructor(@Inject(Db) private readonly db: Db) {}

  @Get("health")
  async health() {
    await this.db.store.ping();
    return { ok: true };
  }

  @Get("api/state")
  async state(@Headers("x-space") id: string) {
    return { ...(await this.db.store.state(await this.db.space(id))), model: hasModel() };
  }

  @Post("api/comments")
  async send(@Headers("x-space") id: string, @Body() b: Record<string, unknown> = {}) {
    const space = await this.db.space(id);
    if (typeof b.key !== "string" || !UUID.test(b.key)) throw wrong("The comment has no key. Load the page again.");
    const body = text(b.text, "The comment", 3000);
    const { visit, people } = await this.db.store.visit(space, String(b.visitId));
    const known = await this.db.store.already(space, b.key, visit.id, body);
    if (known !== null) return { commentId: known, repeated: true };
    const { answer, source } = await propose(body, visit, people);
    return this.db.store.save(space, b.key, visit, body, answer, source);
  }

  /** Runs the check on a given answer, or on a new one from the model. Saves nothing. */
  @Post("api/check")
  async check(@Headers("x-space") id: string, @Body() b: Record<string, unknown> = {}) {
    const space = await this.db.space(id);
    const k = await this.db.store.comment(space, number(b.commentId));
    const { visit, people } = await this.db.store.visit(space, k.visitId);
    if (b.answer === undefined) {
      const { answer, source } = await propose(k.text, visit, people);
      return { source, answer: JSON.stringify({ pieces: answer }, null, 2), ...check(k.text, visit, people, answer) };
    }
    const raw = text(b.answer, "The answer", 20_000);
    try {
      return { source: "", answer: raw, ...check(k.text, visit, people, parseAnswer(raw, new Set(people.map((p) => p.id)))) };
    } catch (e) {
      if (e instanceof BadAnswer) throw wrong(`${e.message} The app would use its plain rules instead.`);
      throw e;
    }
  }

  @Post("api/pieces/:id/decide")
  async decide(@Headers("x-space") id: string, @Param("id") piece: string, @Body() b: Record<string, unknown> = {}) {
    const space = await this.db.space(id);
    if (!["send", "manager", "safety", "drop", "read"].includes(String(b.action))) throw wrong("Choose what to do with this part.");
    const ids = Array.isArray(b.caregiverIds) ? b.caregiverIds.filter((x): x is string => typeof x === "string").slice(0, 10) : [];
    await this.db.store.decide(space, number(piece), { action: b.action as Decision["action"], caregiverIds: ids });
    return { ok: true };
  }

  @Post("api/pieces/:id/not-me")
  async notMe(@Headers("x-space") id: string, @Param("id") piece: string, @Body() b: Record<string, unknown> = {}) {
    const space = await this.db.space(id);
    await this.db.store.notMe(space, number(piece), text(b.caregiverId, "The caregiver", 40));
    return { ok: true };
  }

  @Post("api/caregivers")
  async add(@Headers("x-space") id: string, @Body() b: Record<string, unknown> = {}) {
    const space = await this.db.space(id);
    const name = text(b.name, "The name", 80);
    if (!/^\p{L}[\p{L}'’. -]+$/u.test(name)) throw wrong("Write the name with letters only.");
    if (!ROLES.includes(String(b.role))) throw wrong("Choose a job from the list.");
    if (b.shift !== "day" && b.shift !== "night") throw wrong("Choose day or night.");
    await this.db.store.addCaregiver(space, String(b.visitId), name, text(b.goesBy ?? "", "The short name", 80, true), String(b.role), b.shift);
    return { ok: true };
  }

  @Post("api/reset")
  @HttpCode(201)
  async reset(@Headers("x-space") id: string) {
    await this.db.store.reset(await this.db.space(id));
    return { ok: true };
  }
}

export async function createApp(web?: string): Promise<INestApplication> {
  const url = process.env.DATABASE_URL;
  if (!url) throw new Error("Set DATABASE_URL, for example mysql://root:root@127.0.0.1:3306/app");
  const store = await Store.open(url);
  @Module({ controllers: [Api], providers: [Db, { provide: "STORE", useValue: store }] })
  class AppModule {}
  const app = await NestFactory.create<NestExpressApplication>(AppModule, { logger: ["error", "warn"], bodyParser: false });
  app.useBodyParser("json", { limit: "60kb" });
  app.disable("x-powered-by");
  app.use((req: { path: string }, res: { setHeader: (k: string, v: string) => void }, next: () => void) => {
    if (req.path.startsWith("/api")) res.setHeader("Cache-Control", "no-store");
    next();
  });
  if (web) {
    app.useStaticAssets(web);
    // An address that does not exist leads to the page, not to an error in JSON.
    app.use((req: { method: string; path: string }, res: { redirect: (to: string) => void }, next: () => void) =>
      req.method === "GET" && !/^\/(api|health)(\/|$)/.test(req.path) ? res.redirect("/") : next());
  }
  app.enableShutdownHooks();
  return app;
}
