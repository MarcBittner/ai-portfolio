import 'reflect-metadata';
import { fork, type ChildProcess } from 'node:child_process';
import { join } from 'node:path';
import {
  Body, Catch, Controller, Get, Header, Headers, HttpCode, HttpException, Inject, Injectable, Module, Param, Post,
  type ArgumentsHost, type ExceptionFilter, type OnApplicationShutdown,
} from '@nestjs/common';
import { NestFactory } from '@nestjs/core';
import type { NestExpressApplication } from '@nestjs/platform-express';

import { migrate, open } from './db';
import { release } from './engine';
import { Refused, Store } from './store';
import type { Fields } from './tools';

interface Response { status(n: number): { json(b: unknown): unknown } }

const WS = /^[a-z0-9-]{8,40}$/;

/** Runs move in a process of their own. When it dies, its runs go back in the queue and a new one starts. */
@Injectable()
export class Workers implements OnApplicationShutdown {
  private child?: ChildProcess;
  private count = 0;
  private stopping = false;
  readonly db = open();

  async start() { await migrate(this.db); this.spawn(); }

  private spawn() {
    if (this.stopping) return;
    const name = `w${++this.count}-${process.pid}`;
    const child = fork(join(__dirname, 'worker.js'), [name], { execArgv: ['--max-old-space-size=48'] });
    this.child = child;
    child.on('error', (e) => console.error('worker:', e.message));
    child.on('exit', () => {
      const again = () => release(this.db, name).catch((e) => { if (!this.stopping) { console.error('release:', e.message); setTimeout(again, 1000); } });
      if (!this.stopping) void again();
      setTimeout(() => this.spawn(), this.count % 20 === 0 ? 1000 : 50);
    });
  }

  poke() { if (this.child?.connected) this.child.send('go', () => undefined); }

  async onApplicationShutdown() {
    this.stopping = true;
    this.child?.kill('SIGKILL');
    await this.db.pool.end();
  }
}

@Catch()
class Errors implements ExceptionFilter {
  catch(e: unknown, host: ArgumentsHost) {
    const res = host.switchToHttp().getResponse<Response>();
    if (e instanceof Refused) return res.status(e.status).json({ message: e.message, problems: e.problems });
    const status = e instanceof HttpException ? e.getStatus() : Number((e as { status?: number })?.status) || 500;
    if (status >= 500) console.error(e);
    const text = status === 413 ? 'That is too much text.' : status === 404 ? 'There is nothing at this address.' : status < 500 ? 'This request cannot be read.' : 'Something went wrong here. Press Reset sample data and try again.';
    return res.status(status >= 500 ? 500 : status).json({ message: text, problems: [] });
  }
}

@Controller()
class Api {
  constructor(@Inject(Store) private store: Store, @Inject(Workers) private workers: Workers) {}

  @Get('health')
  async health() { await this.workers.db.query('select 1'); return { ok: true }; }

  private async ws(id: string | undefined) {
    if (!id || !WS.test(id)) throw new Refused(422, 'The header x-workspace is missing.');
    await this.store.ensure(id);
    return id;
  }

  @Get('api/state') @Header('Cache-Control', 'private, no-store')
  async state(@Headers('x-workspace') w: string) { return this.store.state(await this.ws(w)); }

  @Get('api/runs/:id') @Header('Cache-Control', 'private, no-store')
  async run(@Headers('x-workspace') w: string, @Param('id') id: string) { return this.store.run(await this.ws(w), id); }

  @Post('api/workflows/:name/check') @HttpCode(200)
  async check(@Headers('x-workspace') w: string, @Param('name') name: string, @Body() b: Fields) { return this.store.check(await this.ws(w), name, b?.source); }

  @Post('api/workflows/:name/deploy') @HttpCode(200)
  async deploy(@Headers('x-workspace') w: string, @Param('name') name: string, @Body() b: Fields) {
    return this.store.deploy(await this.ws(w), name, b?.source, b?.token, b?.keep);
  }

  @Post('api/cards/:id') @HttpCode(200)
  async decide(@Headers('x-workspace') w: string, @Param('id') id: string, @Body() b: Fields) {
    return this.store.decide(await this.ws(w), id, b?.approve, b?.kill_worker);
  }

  @Post('api/events') @HttpCode(200)
  async event(@Headers('x-workspace') w: string, @Body() b: Fields) { return this.store.event(await this.ws(w), b); }

  @Post('api/reset') @HttpCode(200)
  async reset(@Headers('x-workspace') w: string) { await this.store.reset(await this.ws(w)); return { ok: true }; }
}

@Module({
  controllers: [Api],
  providers: [Workers, { provide: Store, useFactory: (w: Workers) => new Store(w.db, () => w.poke()), inject: [Workers] }],
})
class AppModule {}

export async function createApp(port: number) {
  const app = await NestFactory.create<NestExpressApplication>(AppModule, { logger: ['error', 'warn'] });
  app.enableShutdownHooks();
  app.useGlobalFilters(new Errors());
  app.useStaticAssets(join(__dirname, '..', 'public'));
  await app.get(Workers).start();
  await app.listen(port, '0.0.0.0');
  return app;
}
