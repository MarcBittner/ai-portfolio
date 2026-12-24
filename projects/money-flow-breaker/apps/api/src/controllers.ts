import { BadRequestException, Body, Controller, Delete, Get, HttpCode, NotFoundException, Param, Post, Query, Req, UnprocessableEntityException, ConflictException, Res } from '@nestjs/common';
import type { RawBodyRequest } from '@nestjs/common';
import type { Request, Response } from 'express';
import { AccountShape, BadSignature, ChargeShape, GuardsShape, LinkShape, MoveShape, PayoutShape, Refused } from 'gift-flow';
import type { Guards } from 'gift-flow';
import { z } from 'zod';
import { Database } from './database.js';
import { Kill } from './kill.js';
import { Maps } from './maps.js';
import { Tasks } from './tasks.js';
import { Browser } from './visitor.js';
import { ZodPipe } from './zod.pipe.js';

const WithGuards = z.strictObject({ guards: GuardsShape });
const AskForMap = WithGuards.extend({ again: z.boolean().default(false) });
const Replay = z.strictObject({ guards: GuardsShape, caseId: z.string().min(1).max(1000) });
const Answer = z.strictObject({ runId: z.uuid(), key: z.string().min(1).max(200), action: z.string().regex(/^[a-z]+$/) });
const Id = new ZodPipe(z.uuid());

@Controller()
export class HealthController {
  constructor(private readonly database: Database) {}
  @Get('health')
  async health() {
    await this.database.db.$queryRaw`select 1`;
    return { status: 'ok' };
  }
}

@Controller('api')
export class ApiController {
  constructor(
    private readonly maps: Maps,
    private readonly tasks: Tasks,
    private readonly kill: Kill,
    private readonly database: Database,
  ) {}

  @Get('state')
  state() {
    return this.maps.state();
  }

  @Post('map')
  @HttpCode(202)
  async map(@Browser() browser: string, @Body(new ZodPipe(AskForMap)) { guards, again }: z.infer<typeof AskForMap>) {
    await this.database.seen(browser);
    return this.maps.startMap(browser, guards, again);
  }
  @Post('pairs')
  @HttpCode(202)
  async pairs(@Browser() browser: string, @Body(new ZodPipe(WithGuards)) { guards }: { guards: Guards }) {
    await this.database.seen(browser);
    return this.tasks.view(this.maps.startPairs(browser, guards));
  }
  @Post('kill')
  @HttpCode(202)
  async startKill(@Browser() browser: string, @Body(new ZodPipe(WithGuards)) { guards }: { guards: Guards }) {
    await this.database.seen(browser);
    return this.tasks.view(this.kill.start(browser, guards));
  }
  @Get('tasks/:id')
  task(@Browser() browser: string, @Param('id', Id) id: string) {
    const task = this.tasks.find(id, browser);
    if (!task) throw new NotFoundException('There is no such run.');
    return this.tasks.view(task);
  }
  @Delete('tasks/:id')
  stop(@Browser() browser: string, @Param('id', Id) id: string) {
    const task = this.tasks.find(id, browser);
    if (!task) throw new NotFoundException('There is no such run.');
    this.tasks.stop(task);
    return this.tasks.view(task);
  }

  @Post('replays')
  @HttpCode(200)
  async replay(@Browser() browser: string, @Body(new ZodPipe(Replay)) { guards, caseId }: z.infer<typeof Replay>) {
    await this.database.seen(browser);
    return this.maps.replay(browser, guards, caseId);
  }
  @Get('runs/:id')
  async run(@Browser() browser: string, @Param('id', Id) id: string) {
    const records = await this.database.records(browser, id);
    if (!records) throw new NotFoundException('There is no such run.');
    return records;
  }
  @Get('questions')
  questions(@Browser() browser: string) {
    return this.database.questions(browser);
  }
  @Post('answers')
  @HttpCode(200)
  async answer(@Browser() browser: string, @Body(new ZodPipe(Answer)) { runId, key, action }: z.infer<typeof Answer>) {
    const open = (await this.database.questions(browser)).find((q) => q.runId === runId && q.key === key);
    if (!open) throw new NotFoundException('There is no such question.');
    if (open.answer) throw new ConflictException('This question is already answered.');
    if (!(open.actions as { id: string }[]).some((a) => a.id === action)) throw new UnprocessableEntityException('This question has no such action.');
    return this.maps.answer(browser, runId, `${key}=${action}`);
  }
  @Post('reset')
  @HttpCode(200)
  reset(@Browser() browser: string) {
    return this.database.reset(browser);
  }
}

/** The two invented companies over HTTP, for the run with real processes. Not reachable through the public port. */
@Controller('stand-ins/:session')
export class StandInController {
  constructor(private readonly kill: Kill) {}
  private companies(session: string) {
    const s = this.kill.session(session);
    if (!s) throw new NotFoundException();
    return s;
  }
  private answer<T>(work: () => T): T {
    try {
      return work();
    } catch (error) {
      if (error instanceof Refused) throw new UnprocessableEntityException(error.message);
      throw error;
    }
  }
  @Get(':company/find')
  find(@Param('session', Id) id: string, @Param('company') company: string, @Query('reference', new ZodPipe(z.string())) reference: string) {
    const s = this.companies(id);
    return { found: (company === 'payments' ? s.payments : s.broker).find(reference) };
  }
  @Get(':company/events')
  events(@Param('session', Id) id: string, @Param('company') company: string, @Query('reference', new ZodPipe(z.string())) reference: string) {
    const s = this.companies(id);
    return { events: (company === 'payments' ? s.payments : s.broker).events(reference) };
  }
  @Post('payments/charge')
  charge(@Param('session', Id) id: string, @Body(new ZodPipe(ChargeShape)) body: z.infer<typeof ChargeShape>) {
    return this.answer(() => this.companies(id).payments.charge(body));
  }
  @Post('brokerage/move')
  async move(@Param('session', Id) id: string, @Body(new ZodPipe(MoveShape)) body: z.infer<typeof MoveShape>, @Res() response: Response) {
    const s = this.companies(id);
    const reply = this.answer(() => s.broker.move(body));
    if (await s.moved()) response.json(reply);
    else response.destroy();
  }
  @Post('brokerage/account')
  account(@Param('session', Id) id: string, @Body(new ZodPipe(AccountShape)) body: z.infer<typeof AccountShape>) {
    return this.answer(() => this.companies(id).broker.openAccount(body));
  }
  @Post('brokerage/link')
  link(@Param('session', Id) id: string, @Body(new ZodPipe(LinkShape)) body: z.infer<typeof LinkShape>) {
    return this.answer(() => this.companies(id).broker.linkBank(body));
  }
  @Post('brokerage/payout')
  payout(@Param('session', Id) id: string, @Body(new ZodPipe(PayoutShape)) body: z.infer<typeof PayoutShape>) {
    return this.answer(() => this.companies(id).broker.payOut(body));
  }
}

@Controller('hooks')
export class HookController {
  constructor(private readonly kill: Kill) {}
  @Post(':run')
  @HttpCode(200)
  async hook(@Param('run', Id) run: string, @Req() request: RawBodyRequest<Request>) {
    try {
      const taken = await this.kill.hook(run, request.rawBody?.toString('utf8') ?? '', request.header('x-signature') ?? '');
      if (!taken) throw new ConflictException('Not now. Send it again.');
      return { ok: true };
    } catch (error) {
      if (error instanceof BadSignature) throw new BadRequestException(error.message);
      throw error;
    }
  }
}
