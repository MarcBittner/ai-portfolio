import { Injectable } from '@nestjs/common';
import type { OnApplicationBootstrap, OnModuleDestroy } from '@nestjs/common';
import { Connections, databaseUrl, ownView } from 'gift-flow';
import type { Db } from 'gift-flow';
import { Tasks } from './tasks.js';

const KEEP_MS = 60 * 60_000;

/** Rows of visitors. Every query for one visitor goes through the run's browser id. */
@Injectable()
export class Database implements OnApplicationBootstrap, OnModuleDestroy {
  readonly connections = new Connections(databaseUrl());
  readonly db: Db = this.connections.take().db;
  private timer?: NodeJS.Timeout;

  constructor(private readonly tasks: Tasks) {}

  onApplicationBootstrap() {
    this.timer = setInterval(() => void this.removeOld().catch((e: unknown) => console.error('cleanup failed', e)), 60_000);
  }
  async onModuleDestroy() {
    clearInterval(this.timer);
    await this.connections.close();
  }

  async seen(browserId: string) {
    const lastSeen = new Date();
    await this.db.browser.upsert({ where: { id: browserId }, create: { id: browserId, lastSeen }, update: { lastSeen } });
  }
  async removeOld(now = new Date()) {
    const old = new Date(now.getTime() - KEEP_MS);
    await this.db.run.deleteMany({ where: { createdAt: { lt: old } } });
    await this.db.browser.deleteMany({ where: { lastSeen: { lt: old } } });
    this.tasks.forgetOld(now.getTime());
  }
  async reset(browserId: string) {
    this.tasks.stopAll(browserId);
    const { count } = await this.db.run.deleteMany({ where: { browserId } });
    return { removedRuns: count };
  }
  async questions(browserId: string) {
    const runs = await this.db.run.findMany({
      where: { browserId, questions: { some: {} } },
      orderBy: { createdAt: 'desc' },
      take: 20,
      include: { questions: { orderBy: { at: 'asc' } } },
    });
    return runs.flatMap((r) =>
      r.questions.map((q) => ({ runId: r.id, caseId: r.caseId, key: q.key, who: q.who, title: q.title, facts: q.facts, actions: q.actions, answer: q.answer })),
    );
  }
  run = (browserId: string, id: string) => this.db.run.findFirst({ where: { id, browserId } });
  async records(browserId: string, id: string) {
    if (!(await this.run(browserId, id))) return null;
    const [view, entries] = [
      await ownView(this.db, id),
      await this.db.entry.findMany({ where: { runId: id }, orderBy: { seq: 'asc' }, select: { movement: true, account: true, cents: true, reference: true, reverses: true, memo: true, at: true } }),
    ];
    return { ...view, entries };
  }
}
