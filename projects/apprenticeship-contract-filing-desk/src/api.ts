import { ArgumentsHost, Body, Catch, Controller, ExceptionFilter, Get, Headers, HttpException, Module, Param, Post, Res } from "@nestjs/common";
import { randomUUID } from "node:crypto";
import type { Response } from "express";
import { ContractInput, FAULTS, Fault, Handler, Rejected, parseInput } from "./domain";
import { Filing } from "./filing";
import { Faults } from "./partners";
import { CASES, Review } from "./review";
import { Store } from "./store";
import { Watch } from "./watch";

const LIMIT = 60;

function visitorOf(v: string | undefined) {
  if (!v || !/^[0-9a-f-]{36}$/.test(v)) throw new Rejected(422, "x-visitor header: a UUID");
  return v;
}

const SEED: [Handler, Fault, Omit<ContractInput, "amountCents"> & { amountEuros: number }][] = [
  ["v2", "none", { cfaRef: "CFA-2026-0412", apprentice: "Inès Moreau", employer: "Boulangerie Lumen", diploma: "CAP Boulanger", funder: "OPCO Exemple", amountEuros: 7450, startDate: "2026-09-01" }],
  ["v2", "funder-unavailable", { cfaRef: "CFA-2026-0413", apprentice: "Yanis Petit", employer: "Atelier Vireo", diploma: "BTS Électrotechnique", funder: "OPCO Exemple", amountEuros: 8900, startDate: "2026-09-07" }],
  ["v1", "signature-reply-lost", { cfaRef: "CFA-2026-0414", apprentice: "Lina Faure", employer: "Cabinet Orme", diploma: "BTS Comptabilité", funder: "OPCO Exemple", amountEuros: 8333.33, startDate: "2026-09-14" }],
];

@Controller()
export class Api {
  constructor(private readonly store: Store, private readonly filing: Filing, private readonly review: Review, private readonly watch: Watch) {}

  @Get("health")
  async health() {
    await this.store.ping();
    return { ok: true };
  }

  private async seed(visitor: string) {
    if (!await this.store.redis.set(`seeded:${visitor}`, "1", "EX", 6 * 3600, "NX")) return;
    for (const [handler, fault, raw] of SEED) {
      const input = parseInput(raw);
      const faults = new Faults(fault);
      const first = await this.filing.intake(visitor, handler, `seed-${raw.cfaRef}`, input, faults);
      // The old version's client resends after a timeout, which is where the duplicate comes from.
      if (handler === "v1" && first.http >= 300) await this.filing.intake(visitor, handler, "seed-resend", input, faults);
    }
  }

  @Get("api/contracts")
  async list(@Headers("x-visitor") v: string) {
    const visitor = visitorOf(v);
    await this.seed(visitor);
    return this.store.contracts.find({ visitor }, { projection: { visitor: 0, bodyHash: 0 } }).sort({ createdAt: -1 }).toArray();
  }

  @Post("api/contracts")
  async create(@Headers("x-visitor") v: string, @Headers("idempotency-key") key: string, @Body() body: any, @Res({ passthrough: true }) res: Response) {
    const visitor = visitorOf(v);
    const handler: Handler = body?.handler === "v1" ? "v1" : "v2";
    const fault: Fault = FAULTS.includes(body?.fault) ? body.fault : "none";
    const input = parseInput(body);
    if (await this.store.contracts.countDocuments({ visitor }) >= LIMIT) throw new Rejected(409, "Demo limit reached. Press Reset demo data.");
    const out = await this.filing.intake(visitor, handler, key ?? "", input, new Faults(fault));
    res.status(out.http);
    return out;
  }

  @Post("api/contracts/:id/resume")
  async resume(@Headers("x-visitor") v: string, @Param("id") id: string, @Res({ passthrough: true }) res: Response) {
    const out = await this.filing.run(visitorOf(v), id, new Faults("none"));
    res.status(out.http);
    return out;
  }

  @Get("api/watch")
  async alerts(@Headers("x-visitor") v: string) {
    const visitor = visitorOf(v);
    await this.seed(visitor);
    return this.watch.check(visitor);
  }

  @Get("api/cases")
  cases() { return CASES.map(({ id, title, comment }) => ({ id, title, comment })); }

  @Post("api/review")
  async runReview(@Headers("x-visitor") v: string) {
    const release = await this.store.lock(`review:${visitorOf(v)}`);
    if (!release) throw new Rejected(409, "The review is already running");
    try { return await this.review.all(); } finally { await release(); }
  }

  @Post("api/reset")
  async reset(@Headers("x-visitor") v: string) {
    const visitor = visitorOf(v);
    await this.store.clear(visitor);
    return { ok: true, run: randomUUID().slice(0, 8) };
  }
}

@Catch()
export class Errors implements ExceptionFilter {
  catch(e: unknown, host: ArgumentsHost) {
    const res = host.switchToHttp().getResponse<Response>();
    if (e instanceof Rejected) return res.status(e.http).json({ message: e.message });
    if (e instanceof HttpException) return res.status(e.getStatus()).json({ message: e.message });
    const status = (e as { status?: number }).status;
    if (status && status >= 400 && status < 500) return res.status(status).json({ message: "Request not accepted" });
    console.error(e);
    return res.status(500).json({ message: "Something went wrong" });
  }
}

@Module({ controllers: [Api], providers: [Store, Filing, Review, Watch] })
export class AppModule {}
