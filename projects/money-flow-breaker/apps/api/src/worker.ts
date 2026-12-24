import 'reflect-metadata';
import { Injectable, Module } from '@nestjs/common';
import type { OnApplicationBootstrap } from '@nestjs/common';
import { NestFactory } from '@nestjs/core';
import { companiesOverHttp, Connections, databaseUrl, GuardsShape, NORMAL_TIMING, work } from 'gift-flow';
import { plainProcess, stepOf } from 'money-flow-breaker';
import type { Process } from 'money-flow-breaker';
import { z } from 'zod';

/* A worker as its own process. It knows its run, the database and the address of the companies. Nothing else. */

const env = z
  .object({ RUN_ID: z.uuid(), GUARDS: z.string(), COMPANIES_URL: z.url(), LEASE_MS: z.coerce.number().int().positive() })
  .parse(process.env);

/** Prints each call and each save, so the page can show what this process did. */
const loud = (quiet: Process): Process => ({
  ...quiet,
  call: (name, send) => {
    console.log(`asks: ${stepOf(name)}`);
    return quiet.call(name, send);
  },
  saved: async (name) => console.log(`saves: ${stepOf(name)}`),
});

@Injectable()
class Worker implements OnApplicationBootstrap {
  onApplicationBootstrap() {
    void this.loop();
  }
  private async loop() {
    const context = {
      db: new Connections(databaseUrl()).take().db,
      runId: env.RUN_ID,
      guards: GuardsShape.parse(JSON.parse(env.GUARDS)),
      process: loud(plainProcess(`pid ${process.pid}`)),
      ...companiesOverHttp(env.COMPANIES_URL),
      secret: '',
      timing: { ...NORMAL_TIMING, lease: env.LEASE_MS },
    };
    for (;;) {
      if (!(await work(context))) await new Promise((r) => setTimeout(r, 50));
    }
  }
}

@Module({ providers: [Worker] })
class WorkerModule {}

await NestFactory.createApplicationContext(WorkerModule, { logger: ['error'] });
