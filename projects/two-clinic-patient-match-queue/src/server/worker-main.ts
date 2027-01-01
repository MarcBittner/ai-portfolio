import { loadMappings } from '../mappings/index.js';
import { openDb } from './db.js';
import { redisFor, startWorker } from './queue.js';

// A worker on its own, as it would run beside the API when one process is not enough.
const env = process.env;
startWorker({
  name: env.QUEUE_NAME ?? 'clinic-messages',
  connection: redisFor(env.REDIS_URL ?? 'redis://127.0.0.1:6379/0'),
  db: await openDb(env.DATABASE_URL ?? 'postgres://postgres:postgres@127.0.0.1:5432/app'),
  mappings: await loadMappings(),
  chartUrl: env.CHART_URL!,
  lockMs: env.WORKER_LOCK_MS ? Number(env.WORKER_LOCK_MS) : undefined,
  pause: env.WORKER_PAUSE as 'before' | 'after' | undefined,
});
