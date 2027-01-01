import type { AddressInfo } from 'node:net';
import { loadMappings } from '../mappings/index.js';
import { chartService } from './chart.js';
import { openDb } from './db.js';
import { openDesk } from './desk.js';
import { openQueue, redisFor, startWorker } from './queue.js';

export async function startSystem(options: { queueName?: string; worker?: boolean } = {}) {
  const db = await openDb(process.env.DATABASE_URL ?? 'postgres://postgres:postgres@127.0.0.1:5432/app');
  const connection = redisFor(process.env.REDIS_URL ?? 'redis://127.0.0.1:6379/0');
  const name = options.queueName ?? process.env.QUEUE_NAME ?? 'clinic-messages';
  const mappings = await loadMappings();
  const queue = openQueue(name, connection);
  const server = chartService(db).listen(0, '127.0.0.1');
  await new Promise((done) => server.once('listening', done));
  const chartUrl = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  const worker = options.worker === false ? undefined : startWorker({ name, connection, db, mappings, chartUrl });
  const desk = openDesk(db, queue, mappings);

  async function close() {
    await worker?.close();
    await queue.close();
    server.close();
    connection.disconnect();
    await db.end();
  }
  return { db, connection, queue, desk, chartUrl, close };
}

export type System = Awaited<ReturnType<typeof startSystem>>;
