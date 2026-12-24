import { BadChangeError, ToolContext, TransientError, Workflow } from './engine';

export const SERVICES = ['deposits-api', 'card-authorizer', 'rewards-ledger', 'payroll-ingest'];

const PIPELINES: Record<string, { install: number; lint: number; unit: number; integration: number; image: number }> = {
  'deposits-api': { install: 7, lint: 3, unit: 9, integration: 22, image: 6 },
  'card-authorizer': { install: 6, lint: 2, unit: 12, integration: 27, image: 5 },
  'rewards-ledger': { install: 8, lint: 3, unit: 7, integration: 18, image: 7 },
  'payroll-ingest': { install: 5, lint: 2, unit: 6, integration: 31, image: 4 },
};

const CACHED_INSTALL = 1;
const SHARDS = 4;

/** Simulated CI system, cluster and pull request host: each call can fail the way the chosen fault says. */
function dependency(ctx: ToolContext, name: string): void {
  if (ctx.fault === 'outage') throw new TransientError(`${name} timed out`);
  if (ctx.fault === 'flaky' && ctx.attempt < 3) throw new TransientError(`${name} timed out`);
}

const total = (p: (typeof PIPELINES)[string]) => p.install + p.lint + p.unit + p.integration + p.image;

export const WORKFLOWS: Workflow[] = [
  {
    id: 'speed-up-ci',
    title: 'Speed up a slow CI pipeline',
    goal: 'The agent reads stage timings, opens a pull request and waits for a person before merging.',
    steps: [
      {
        id: 'read',
        title: 'Read pipeline timings',
        needs: [],
        run: (c) => {
          const p = PIPELINES[c.service];
          c.data.beforeMinutes = total(p);
          return `${total(p)} min today: install ${p.install}, lint ${p.lint}, unit ${p.unit}, integration ${p.integration}, image ${p.image}`;
        },
      },
      {
        id: 'cache',
        title: 'Plan dependency cache',
        needs: ['read'],
        run: (c) => {
          const saved = PIPELINES[c.service].install - CACHED_INSTALL;
          c.data.cacheSaved = saved;
          return `cache installs by lockfile hash, saves ${saved} min`;
        },
      },
      {
        id: 'shard',
        title: 'Plan test shards',
        needs: ['read'],
        run: (c) => {
          const t = PIPELINES[c.service].integration;
          const saved = t - Math.ceil(t / SHARDS);
          c.data.shardSaved = saved;
          return `split integration tests into ${SHARDS} shards, saves ${saved} min`;
        },
      },
      {
        id: 'pr',
        title: 'Open pull request',
        needs: ['cache', 'shard'],
        run: (c) => {
          dependency(c, 'git host');
          return `"ci(${c.service}): cache installs, shard integration tests"`;
        },
      },
      {
        id: 'ci',
        title: 'Run CI on the pull request',
        needs: ['pr'],
        run: (c) => {
          dependency(c, 'CI runner');
          if (c.fault === 'bad-change') throw new BadChangeError('2 integration tests share a database and fail when sharded');
          c.data.afterMinutes = Number(c.data.beforeMinutes) - Number(c.data.cacheSaved) - Number(c.data.shardSaved);
          return `all checks green in ${c.data.afterMinutes} min`;
        },
      },
      {
        id: 'merge',
        title: 'Merge to main',
        needs: ['ci'],
        needsApproval: true,
        run: (c) => {
          dependency(c, 'git host');
          return `merged: pipeline ${c.data.beforeMinutes} min to ${c.data.afterMinutes} min`;
        },
      },
    ],
    undo: { title: 'Close pull request', run: () => 'branch closed, main untouched' },
  },
  {
    id: 'canary-release',
    title: 'Release through a canary',
    goal: 'Build, test, send 5% of traffic, check errors, and ask before the rest.',
    steps: [
      { id: 'build', title: 'Build image', needs: [], run: (c) => `image ${c.service}:candidate built` },
      { id: 'test', title: 'Run tests', needs: ['build'], run: (c) => (dependency(c, 'CI runner'), 'tests passed') },
      {
        id: 'canary',
        title: 'Deploy canary to 5%',
        needs: ['test'],
        run: (c) => (dependency(c, 'cluster API'), '5% of traffic on the new version'),
      },
      {
        id: 'watch',
        title: 'Check canary error rate',
        needs: ['canary'],
        run: (c) => {
          if (c.fault === 'bad-change') throw new BadChangeError('error rate 4.8% is above the 1% limit');
          return 'error rate 0.2%, limit 1%';
        },
      },
      {
        id: 'promote',
        title: 'Promote to 100%',
        needs: ['watch'],
        needsApproval: true,
        run: (c) => (dependency(c, 'cluster API'), 'all traffic on the new version'),
      },
    ],
    undo: { title: 'Roll back', run: (c) => `${c.service} back on the previous version` },
  },
];
