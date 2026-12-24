import { randomUUID } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { InMemoryTransport } from '@modelcontextprotocol/sdk/inMemory.js';
import { Injectable, NotFoundException, UnprocessableEntityException } from '@nestjs/common';
import type { OnApplicationBootstrap } from '@nestjs/common';
import { FIRST_VERSION, giftFlow, GUARDS, ROWS, SAFE_VERSION, without } from 'gift-flow';
import type { Guards } from 'gift-flow';
import { ALL_KINDS, describeCase, explore, isWrong, parseCaseId, runCase, shortest } from 'money-flow-breaker';
import type { CaseResult, Exploration, Kind, Verdict } from 'money-flow-breaker';
import { breakerServer } from 'money-flow-breaker/mcp';
import { Database } from './database.js';
import { Tasks } from './tasks.js';
import type { Task } from './tasks.js';

const PARALLEL = 2;
const WEIGHT: Verdict[] = ['twice', 'false "done"', 'lost', 'stuck', 'asks a person', 'fine'];
const worse = (a: { verdict: Verdict }, b: { verdict: Verdict }) => WEIGHT.indexOf(a.verdict) - WEIGHT.indexOf(b.verdict);
/** The case the tour opens first. */
const WORST = 'buy/move the money to the portfolio: crash after the call [account]';

interface SmallCase {
  id: string;
  verdict: Verdict;
  says: string | null;
}
export interface MapView {
  guards: Guards;
  wrong: number;
  total: number;
  asks: number;
  ms: number;
  runsPerSecond: number;
  ranAt: string;
  cells: { row: string; kind: Kind; verdict: Verdict; cases: SmallCase[] }[];
}

const small = (c: CaseResult): SmallCase => ({ id: c.id, verdict: c.verdict, says: c.problems[0]?.says ?? null });

const keyOf = (guards: Guards) => GUARDS.filter((g) => guards[g.id]).map((g) => g.id).join();

function mapOf(guards: Guards, e: Exploration): MapView {
  const cells = ROWS.flatMap((row) =>
    ALL_KINDS.flatMap((kind) => {
      const cases = e.cases.filter((c) => c.breaks[0]!.kind === kind && c.breaks[0]!.point.startsWith(`${row.id}/`)).sort(worse).map(small);
      return cases.length ? [{ row: row.id, kind, verdict: cases[0]!.verdict, cases }] : [];
    }),
  );
  return { guards, wrong: e.wrong, total: e.cases.length, asks: e.cases.filter((c) => c.verdict === 'asks a person').length, ms: e.ms, runsPerSecond: e.runsPerSecond, ranAt: new Date().toISOString(), cells };
}

@Injectable()
export class Maps implements OnApplicationBootstrap {
  private first: MapView | null = null;
  private safe: MapView | null = null;
  private agentText: string | null = null;
  private failure: string | null = null;
  /** The newest map of each combination of safeguards. The same code and the same breaks give the same map. */
  private readonly known = new Map<string, MapView>();

  constructor(
    private readonly database: Database,
    private readonly tasks: Tasks,
  ) {}

  /** The two maps of the first screen are run once, here, and shared by all visitors. */
  onApplicationBootstrap() {
    void (async () => {
      this.first = await this.map(FIRST_VERSION);
      this.safe = await this.map(SAFE_VERSION);
      this.agentText = await this.askTheTool();
      // The second stop of the tour asks for this one.
      await this.map(without('askFirst'));
    })().catch((e: unknown) => {
      console.error('the first map failed', e);
      if (!this.agentText) this.failure = 'The first map could not be computed.';
    });
  }

  private flow = (guards: Guards, name = 'Gift flow') => giftFlow(name, guards, { connections: this.database.connections });

  private async map(guards: Guards, task?: Task): Promise<MapView> {
    const result = await explore(this.flow(guards), {
      parallel: PARALLEL,
      signal: task?.stop.signal,
      onProgress: (p) => task && (task.progress = p),
    });
    const map = mapOf(guards, result);
    this.known.set(keyOf(guards), map);
    return map;
  }

  /** What an agent reads for one failing case: the answer of the real MCP tool, asked through the SDK's client. */
  private async askTheTool(): Promise<string> {
    const [here, there] = InMemoryTransport.createLinkedPair();
    const server = breakerServer(() => this.flow(FIRST_VERSION, 'First version'));
    const client = new Client({ name: 'page', version: '1.0.0' });
    await Promise.all([server.connect(there), client.connect(here)]);
    const result = await client.callTool({ name: 'replay_case', arguments: { case: WORST } });
    await client.close();
    return (result.content as { text: string }[])[0]!.text;
  }

  async state() {
    return {
      ready: this.first !== null && this.safe !== null && this.agentText !== null,
      failure: this.failure,
      first: this.first,
      safe: this.safe,
      worst: WORST,
      agentText: this.agentText,
      rows: ROWS,
      kinds: ALL_KINDS,
      guards: GUARDS,
      memoryMb: await memoryMb(),
    };
  }

  startMap(browser: string, guards: Guards, again: boolean) {
    const result = again ? undefined : this.known.get(keyOf(guards));
    if (!result) return this.tasks.view(this.tasks.start('map', browser, (task) => this.map(guards, task)));
    this.tasks.stopKind('map', browser);
    return { id: null, kind: 'map', state: 'done', place: 0, progress: null, result, error: null };
  }

  startPairs = (browser: string, guards: Guards) =>
    this.tasks.start('pairs', browser, async (task) => {
      const e = await explore(this.flow(guards), {
        pairs: true,
        parallel: PARALLEL,
        signal: task.stop.signal,
        onProgress: (p) => (task.progress = p),
      });
      const only = e.smallest.filter((c) => c.breaks.length === 2);
      return { pairs: e.pairs, singlesWrong: e.wrong, onlyTogether: only.length, examples: only.slice(0, 20).map(small), ms: e.ms, runsPerSecond: e.runsPerSecond };
    });

  /** Play one case with the three columns at every step, and keep its rows under this visitor. */
  async replay(browserId: string, guards: Guards, caseId: string, answers: string[] = []) {
    let which;
    try {
      which = parseCaseId(caseId);
    } catch {
      throw new UnprocessableEntityException('This is not the id of a case.');
    }
    if (!['account', 'cash'].includes(which.scenario) || which.breaks.length > 2) throw new UnprocessableEntityException('This is not the id of a case.');
    const runId = randomUUID();
    const flow = giftFlow('Gift flow', guards, { connections: this.database.connections, keep: { browserId, runId, caseId, answers } });
    const task = this.tasks.start('replay', `${browserId}/${runId}`, () => runCase(flow, which, { replay: true, answers }));
    await task.finished;
    if (task.state !== 'done') throw new UnprocessableEntityException(task.error ?? 'The replay was stopped.');
    const r = task.result as Awaited<ReturnType<typeof runCase>>;
    this.tasks.drop(task);
    // The newest replay of a case takes the place of the older one, and of its question.
    await this.database.db.run.deleteMany({ where: { browserId, caseId, id: { not: runId } } });
    if (!r.reached) {
      await this.database.db.run.deleteMany({ where: { id: runId } });
      throw new UnprocessableEntityException('With these safeguards the run never reaches the place of this break.');
    }
    return {
      runId, caseId, guards, answers,
      verdict: r.verdict,
      problems: r.problems.map((p) => p.says),
      frames: r.frames,
      from: r.frames.indexOf(shortest(r)[0]!),
      text: describeCase(r),
      wrong: isWrong(r.verdict),
    };
  }

  async answer(browserId: string, runId: string, answer: string) {
    const run = await this.database.run(browserId, runId);
    if (!run) throw new NotFoundException('There is no such question.');
    // The companies live only as long as a run. The same run is played again, now with the answer.
    return this.replay(browserId, run.guards as unknown as Guards, run.caseId, [...(run.answers as string[]), answer]);
  }
}

/** What the whole container uses, or this process alone where that cannot be read. */
async function memoryMb(): Promise<{ mb: number; of: 'container' | 'API process' }> {
  try {
    const [used, stat] = await Promise.all(['memory.current', 'memory.stat'].map((f) => readFile(`/sys/fs/cgroup/${f}`, 'utf8')));
    const cache = Number(/^inactive_file (\d+)/m.exec(stat!)?.[1] ?? 0);
    return { mb: Math.round((Number(used) - cache) / 1024 / 1024), of: 'container' };
  } catch {
    return { mb: Math.round(process.memoryUsage().rss / 1024 / 1024), of: 'API process' };
  }
}
