import {
  type ArgumentsHost, Body, Catch, Controller, type ExceptionFilter, Get, Header, Headers, HttpCode, HttpException, Inject, Module, Param, Post,
} from "@nestjs/common";
import type { Request, Response } from "express";
import { BadDefinition } from "./definition.js";
import { answer, passTime, start } from "./engine.js";
import type { Dict } from "./resolve.js";
import { createSpace, dump, restore, view } from "./spaces.js";
import { Conflict, type Db, NotFound, Unknown } from "./store.js";
import { TOOLS } from "./tools.js";
import { check, recheck, resume, ship } from "./upgrade.js";

export const DB = "DB";
const isDict = (v: unknown): v is Dict => !!v && typeof v === "object" && !Array.isArray(v);
const invalid = (text: string) => new HttpException({ message: text }, 422);
/** The database keeps no zero character and no half of a character pair. */
const storable = (body: Dict) => {
  if (/\\u(0000|d[89a-f])/i.test(JSON.stringify(body))) throw invalid("The text holds a character that cannot be stored.");
};

@Controller()
export class Api {
  constructor(@Inject(DB) private readonly db: Db) {}

  private async space(id: string | undefined): Promise<string> {
    const found = typeof id === "string" && id !== "template" && (await this.db.query("select 1 from spaces where id = $1", [id])).rows[0];
    if (!found) throw new Unknown("The server does not know this page any more.");
    return id as string;
  }

  @Get("health")
  async health() {
    await this.db.query("select 1");
    return { ok: true };
  }

  @Get("api/tools")
  tools() {
    return Object.entries(TOOLS).map(([name, t]) => ({ name, about: t.about, params: Object.keys(t.params), effect: t.effect }));
  }

  @Post("api/spaces")
  async create(@Body() body: unknown) {
    const saved = isDict(body) ? body.saved : undefined;
    const space = saved ? await restore(this.db, saved) : await createSpace(this.db);
    return { space, ...(await view(this.db, space)) };
  }

  @Get("api/state")
  @Header("cache-control", "no-store")
  async state(@Headers("x-space") id: string) {
    return view(this.db, await this.space(id));
  }

  @Get("api/saved")
  @Header("cache-control", "no-store")
  @Header("content-type", "application/json")
  async saved(@Headers("x-space") id: string) {
    return dump(this.db, await this.space(id));
  }

  @Post("api/check")
  @HttpCode(200)
  async check(@Headers("x-space") id: string, @Body() body: unknown) {
    const space = await this.space(id);
    if (!isDict(body) || typeof body.source !== "string") throw invalid("Send the definition as source.");
    storable(body);
    await check(this.db, space, body.source);
    return view(this.db, space);
  }

  @Post("api/ship")
  @HttpCode(200)
  async ship(@Headers("x-space") id: string, @Body() body: unknown) {
    const space = await this.space(id);
    if (!isDict(body) || typeof body.mark !== "string") throw invalid("Say which checked definition to ship.");
    await ship(this.db, space, body.mark, body.kill === true);
    return view(this.db, space);
  }

  @Post("api/resume")
  @HttpCode(200)
  async resume(@Headers("x-space") id: string) {
    const space = await this.space(id);
    await resume(this.db, space);
    return view(this.db, space);
  }

  @Post("api/asks/:ask")
  @HttpCode(200)
  async answer(@Headers("x-space") id: string, @Param("ask") ask: string, @Body() body: unknown) {
    const space = await this.space(id);
    if (!/^\d{1,8}$/.test(ask) || !isDict(body) || (body.answer !== "yes" && body.answer !== "no")) throw invalid("The answer is yes or no.");
    await answer(this.db, space, Number(ask), body.answer === "yes");
    await recheck(this.db, space);
    return view(this.db, space);
  }

  @Post("api/clock")
  @HttpCode(200)
  async clock(@Headers("x-space") id: string, @Body() body: unknown) {
    const space = await this.space(id);
    const to = isDict(body) && typeof body.to === "string" ? new Date(body.to) : new Date(NaN);
    if (Number.isNaN(to.getTime()) || to.getUTCFullYear() > 2100) throw invalid("Send a date.");
    await passTime(this.db, space, to.toISOString());
    await recheck(this.db, space);
    return view(this.db, space);
  }

  @Post("api/events/:source")
  @HttpCode(200)
  async event(@Headers("x-space") id: string, @Param("source") source: string, @Body() body: unknown) {
    const space = await this.space(id);
    if (!isDict(body)) throw invalid("An event is a JSON object.");
    if (JSON.stringify(body).length > 20_000) throw invalid("An event can have at most 20,000 characters.");
    storable(body);
    const started = await start(this.db, space, source, body);
    await recheck(this.db, space);
    return { ...started, ...(await view(this.db, space)) };
  }
}

@Catch()
export class Errors implements ExceptionFilter {
  catch(error: unknown, host: ArgumentsHost) {
    const res = host.switchToHttp().getResponse<Response>();
    const req = host.switchToHttp().getRequest<Request>();
    const status =
      error instanceof BadDefinition ? 422 : error instanceof Conflict ? 409 : error instanceof NotFound ? 404 : error instanceof Unknown ? 410
      : error instanceof HttpException ? error.getStatus() : ((error as { status?: number }).status ?? 500);
    if (status === 404 && req.method === "GET" && !req.path.startsWith("/api/")) return void res.status(404).type("html").send('<!doctype html><title>Not found</title><p>There is no such page. <a href="/">Back to the suspended runs</a></p>');
    if (status >= 500) console.error(req.method, req.path, error);
    const text =
      status === 413 ? "This is too long." : status === 400 ? "This is not valid JSON." : status >= 500 ? "This did not work. Nothing was changed in part. Try again." : (error as Error).message;
    const body = error instanceof HttpException && status === 422 ? (error.getResponse() as { message: string }).message : text;
    res.status(status >= 502 ? 500 : status).json({ detail: body, problems: error instanceof BadDefinition ? error.problems : undefined });
  }
}

export const apiModule = (db: Db) => {
  @Module({ controllers: [Api], providers: [{ provide: DB, useValue: db }] })
  class ApiModule {}
  return ApiModule;
};
