import { spawn } from 'node:child_process';
import type { ChildProcess } from 'node:child_process';
import { randomBytes, randomUUID } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { Injectable } from '@nestjs/common';
import type { OnModuleDestroy } from '@nestjs/common';
import { Brokerage, giftFlow, give, NORMAL_PACE, ownView, PaymentCompany, receive, sign, STUDENT } from 'gift-flow';
import type { Context, Guards } from 'gift-flow';
import { plainProcess, rowOf, runCase } from 'money-flow-breaker';
import type { Row } from 'money-flow-breaker';
import { Database } from './database.js';
import { Tasks } from './tasks.js';
import type { Task } from './tasks.js';

const WORKER = fileURLToPath(new URL('./worker.js', import.meta.url));
const LEASE_MS = 1500;
/** The brokerage reports a move after this time, and never before worker 2 has had its turn. */
const MOVE_MS = 1000;
const GIVE_UP_MS = 60_000;
const CASE = { scenario: 'account', breaks: [{ point: 'buy/move the money to the portfolio', nth: 1, kind: 'crash after the call' as const }] };

export interface Step {
  ms: number;
  text: string;
  pid: number | null;
}
interface Session {
  payments: PaymentCompany;
  broker: Brokerage;
  secret: string;
  context: Context;
  /** Called while the brokerage already has the move and the worker still waits for the answer. */
  moved: () => Promise<boolean>;
  /** Lets the brokerage send its messages about the move. */
  secondTurnDone: () => void;
  timers: Set<NodeJS.Timeout>;
}

const bought = (rows: Row[]) => rows.filter((r) => r.reference.endsWith('/buy')).reduce((n, r) => n + r.cents, 0);

/** The same case as the first step of the tour, with separate processes, HTTP and SIGKILL. */
@Injectable()
export class Kill implements OnModuleDestroy {
  private readonly sessions = new Map<string, Session>();
  private readonly children = new Set<ChildProcess>();
  /** Set in main.ts, once the port is known. */
  baseUrl = '';

  constructor(
    private readonly database: Database,
    private readonly tasks: Tasks,
  ) {}
  onModuleDestroy() {
    for (const c of this.children) c.kill('SIGKILL');
  }

  session = (id: string) => this.sessions.get(id);
  start = (browser: string, guards: Guards) => this.tasks.start('kill', browser, (task) => this.go(browser, guards, task));

  /** A signed message arrives over HTTP. */
  async hook(runId: string, body: string, signature: string): Promise<boolean> {
    const s = this.sessions.get(runId);
    return s ? receive(s.context, body, signature) : false;
  }

  private open(runId: string, guards: Guards): Session {
    const secret = randomBytes(16).toString('hex');
    const timers = new Set<NodeJS.Timeout>();
    const deliver = (payload: unknown, wait: number, tries = 0) => {
      const timer = setTimeout(() => {
        timers.delete(timer);
        const body = JSON.stringify(payload);
        fetch(`${this.baseUrl}/hooks/${runId}`, { method: 'POST', headers: { 'content-type': 'application/json', 'x-signature': sign(secret, body, new Date()) }, body })
          .then((r) => r.ok)
          .catch(() => false)
          .then((ok) => void (!ok && tries < 5 && this.sessions.has(runId) && deliver(payload, 500, tries + 1)));
      }, wait);
      timers.add(timer);
    };
    let secondTurnDone = () => {};
    const secondTurn = new Promise<void>((resolve) => (secondTurnDone = resolve));
    const world = {
      now: () => new Date(),
      send: (m: { name: string; at: Date; payload: unknown }) => {
        const go = () => deliver(m.payload, Math.max(0, m.at.getTime() - Date.now()));
        // On a slow machine the message would else arrive before worker 2 has started, and that is another case.
        if (rowOf(m.name) === 'buy') void secondTurn.then(() => this.sessions.has(runId) && go());
        else go();
      },
      refusesLater: () => false,
    };
    const pace = { ...NORMAL_PACE, charge: 50, move: MOVE_MS };
    const payments = new PaymentCompany(world, pace);
    const broker = new Brokerage(world, pace);
    return { payments, broker, secret, timers, moved: async () => true, secondTurnDone, context: { db: this.database.db, runId, guards, process: plainProcess('API'), payments, broker, secret } };
  }

  private async go(browserId: string, guards: Guards, task: Task) {
    const { db } = this.database;
    const runId = randomUUID();
    const began = Date.now();
    const steps: Step[] = [];
    const say = (text: string, pid: number | null = null) => {
      steps.push({ ms: Date.now() - began, text, pid });
      task.progress = { steps: [...steps] };
    };
    await db.run.create({ data: { id: runId, browserId, caseId: 'a killed worker', guards } });
    const session = this.open(runId, guards);
    this.sessions.set(runId, session);

    let died = () => {};
    let killedAt = 0;
    let current: ChildProcess;
    const launch = (n: number) => {
      const child = spawn(process.execPath, ['--max-old-space-size=96', WORKER], {
        env: { PATH: process.env.PATH, DATABASE_URL: process.env.DATABASE_URL, RUN_ID: runId, GUARDS: JSON.stringify(guards), COMPANIES_URL: `${this.baseUrl}/stand-ins/${runId}`, LEASE_MS: String(LEASE_MS) },
        stdio: ['ignore', 'pipe', 'inherit'],
      });
      this.children.add(child);
      child.once('exit', () => this.children.delete(child));
      child.stdout.on('data', (d: Buffer) => d.toString().split('\n').filter(Boolean).forEach((l) => say(`Worker ${n}: ${l}`, child.pid)));
      say(`Worker ${n} is started as its own process`, child.pid);
      current = child;
      return child;
    };
    session.moved = async () => {
      if (killedAt) {
        say(`The brokerage got a move of 1,000.00 again, from worker 2`, current.pid);
        return true;
      }
      const victim = current;
      say('The brokerage has done the move of 1,000.00. Its answer has not left yet', victim.pid);
      const gone = new Promise<void>((resolve) => victim.once('exit', (_code, signal) => {
        say(`Worker 1 is gone. Signal: ${signal}`, victim.pid);
        resolve();
      }));
      killedAt = Date.now();
      victim.kill('SIGKILL');
      await gone;
      died();
      return false;
    };

    try {
      const firstDied = new Promise<void>((resolve) => (died = resolve));
      await give(session.context, STUDENT);
      say('A gift of 1,000.00 is saved');
      launch(1);
      const waitFor = async (ready: () => Promise<boolean>) => {
        while (!(await ready())) {
          task.stop.signal.throwIfAborted();
          if (Date.now() - began > GIVE_UP_MS) throw new Error('The run took longer than a minute.');
          await new Promise((r) => setTimeout(r, 50));
        }
      };
      let dead = false;
      void firstDied.then(() => (dead = true));
      await waitFor(async () => dead);
      launch(2);
      await waitFor(async () => (await db.job.count({ where: { runId, kind: 'buy', state: 'accepted' } })) > 0);
      say('The brokerage sends its message: the move is done');
      session.secondTurnDone();
      await waitFor(async () => (await db.job.count({ where: { runId, kind: 'buy', state: 'confirmed' } })) > 0);
      const killToFinishedMs = Date.now() - killedAt;
      say('The portfolio is ready');
      const view = await ownView(db, runId);
      const theirs = session.broker.list();
      const same = await runCase(giftFlow('Gift flow', guards, { connections: this.database.connections }), CASE);
      return {
        runId, steps, killToFinishedMs,
        told: view.told.text,
        ours: bought(view.ours),
        theirs: bought(theirs),
        abandoned: { ours: bought(same.end.ours), theirs: bought(same.end.theirs) },
      };
    } finally {
      this.sessions.delete(runId);
      for (const t of session.timers) clearTimeout(t);
      current!?.kill('SIGKILL');
    }
  }
}
