import "reflect-metadata";
import { BadRequestException, Body, Controller, Get, HttpCode, HttpException, Inject, Module, Post, type DynamicModule, type OnModuleDestroy } from "@nestjs/common";
import { CASES } from "./cases.js";
import { Engine } from "./engine/engine.js";
import { InputError, type Job, type Mode } from "./engine/types.js";
import { suggestFix } from "./fix.js";

const MODES: Mode[] = ["alone", "together", "twice", "resent"];
const MAX_WAITING = 12;

function readJob(body: any): Job {
  for (const [field, label] of [["code", "Handler"], ["setup", "Tables and rows"], ["rules", "Rules"]] as const) {
    if (typeof body?.[field] !== "string") throw new BadRequestException(`${label}: text is missing.`);
  }
  for (const side of ["a", "b"] as const) {
    if (!body[side] || typeof body[side] !== "object" || Array.isArray(body[side])) throw new BadRequestException(`Request ${side.toUpperCase()} must be a JSON object.`);
    if (JSON.stringify(body[side]).length > 4000) throw new BadRequestException(`Request ${side.toUpperCase()} is longer than 4,000 characters.`);
  }
  return { code: body.code, setup: body.setup, rules: body.rules, a: body.a, b: body.b };
}

@Controller()
export class AppController {
  private running = 0;
  constructor(@Inject(Engine) private readonly engine: Engine) {}

  @Get("health")
  async health() {
    if (!(await this.engine.alive())) throw new HttpException("the database does not answer", 503);
    return { ok: true };
  }

  @Get("api/cases")
  cases() {
    return { cases: CASES, model: Boolean(process.env.LLM_GATEWAY_URL) };
  }

  @Post("api/check")
  @HttpCode(200)
  check(@Body() body: any) {
    const job = readJob(body);
    const only = Array.isArray(body.modes) ? MODES.filter((m) => body.modes.includes(m)) : undefined;
    return this.guard(() => this.engine.check(job, only));
  }

  @Post("api/fix")
  @HttpCode(200)
  fix(@Body() body: any) {
    const job = readJob(body);
    return this.guard(() => suggestFix(this.engine, job));
  }

  private async guard<T>(work: () => Promise<T>): Promise<T> {
    if (this.running >= MAX_WAITING) throw new HttpException("Many checks are running. Try again in a moment.", 429);
    this.running++;
    try {
      return await work();
    } catch (e) {
      if (e instanceof InputError) throw new HttpException(e.message, 422);
      throw e;
    } finally {
      this.running--;
    }
  }
}

@Module({})
export class AppModule implements OnModuleDestroy {
  constructor(@Inject(Engine) private readonly engine: Engine) {}

  static with(engine: Engine): DynamicModule {
    return { module: AppModule, controllers: [AppController], providers: [{ provide: Engine, useValue: engine }] };
  }

  onModuleDestroy() {
    return this.engine.stop();
  }
}
