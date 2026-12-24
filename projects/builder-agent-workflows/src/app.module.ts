import { BadRequestException, Body, Controller, Get, HttpCode, Module, NotFoundException, Param, Post } from '@nestjs/common';
import { Engine, Fault } from './engine';
import { SERVICES, WORKFLOWS } from './workflows';

const FAULTS: Fault[] = ['none', 'flaky', 'outage', 'bad-change'];

export async function seed(engine: Engine): Promise<void> {
  const done = engine.submit('canary-release', 'rewards-ledger', 'flaky', 'sample-release').run;
  await engine.settled(done.id);
  engine.approve(done.id, true);
  await engine.settled(done.id);
  const down = engine.submit('canary-release', 'payroll-ingest', 'outage', 'sample-outage').run;
  await engine.settled(down.id);
  const waiting = engine.submit('speed-up-ci', 'deposits-api', 'none', 'sample-speedup').run;
  await engine.settled(waiting.id);
}

export async function createEngine(stepMs = 700): Promise<Engine> {
  let instant = true;
  const engine = new Engine(WORKFLOWS, {
    stepMs,
    sleep: (ms) => (instant ? Promise.resolve() : new Promise((r) => setTimeout(r, ms))),
  });
  await seed(engine);
  instant = false;
  return Object.assign(engine, {
    resetWithSamples: async () => {
      engine.reset();
      instant = true;
      try {
        await seed(engine);
      } finally {
        instant = false;
      }
    },
  });
}

type SeededEngine = Engine & { resetWithSamples: () => Promise<void> };

function guard<T>(fn: () => T): T {
  try {
    return fn();
  } catch (err) {
    throw new BadRequestException((err as Error).message);
  }
}

@Controller()
export class ApiController {
  constructor(private readonly engine: Engine) {}

  @Get('health')
  health() {
    return { ok: true };
  }

  @Get('api/catalog')
  catalog() {
    return { workflows: this.engine.catalog(), services: SERVICES, faults: FAULTS };
  }

  @Get('api/runs')
  runs() {
    return { runs: this.engine.list(), metrics: this.engine.metrics() };
  }

  @Get('api/runs/:id')
  run(@Param('id') id: string) {
    const run = this.engine.get(id);
    if (!run) throw new NotFoundException(`no such run ${id}`);
    return run;
  }

  @Post('api/runs')
  @HttpCode(202)
  submit(@Body() body: { workflow?: string; service?: string; fault?: string; key?: string }) {
    const { workflow = '', service = '', fault = 'none', key = '' } = body ?? {};
    if (!SERVICES.includes(service)) throw new BadRequestException('unknown service');
    if (!FAULTS.includes(fault as Fault)) throw new BadRequestException('unknown fault');
    if (typeof key !== 'string' || !/^[\w.:-]{1,60}$/.test(key)) {
      throw new BadRequestException('request key: 1 to 60 letters, digits, dot, colon or dash');
    }
    return guard(() => this.engine.submit(workflow, service, fault as Fault, key));
  }

  @Post('api/runs/:id/approve')
  approve(@Param('id') id: string) {
    return guard(() => this.engine.approve(id, true));
  }

  @Post('api/runs/:id/reject')
  reject(@Param('id') id: string) {
    return guard(() => this.engine.approve(id, false));
  }

  @Post('api/runs/:id/replay')
  replay(@Param('id') id: string) {
    return guard(() => this.engine.replay(id));
  }

  @Post('api/reset')
  async reset() {
    await (this.engine as SeededEngine).resetWithSamples();
    return { ok: true };
  }
}

@Module({
  controllers: [ApiController],
  providers: [{ provide: Engine, useFactory: () => createEngine() }],
})
export class AppModule {}
