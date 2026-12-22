import { MongoClient } from 'mongodb';
import { createApp } from './app';
import { Service } from './service';

async function connect(url: string): Promise<MongoClient> {
  const deadline = Date.now() + 90_000;
  for (;;) {
    try {
      const client = new MongoClient(url, { serverSelectionTimeoutMS: 2000 });
      await client.connect();
      await client.db('admin').command({ ping: 1 });
      return client;
    } catch (e) {
      if (Date.now() > deadline) throw e;
      await new Promise((r) => setTimeout(r, 1000));
    }
  }
}

async function main(): Promise<void> {
  const url = process.env.MONGO_URL;
  if (!url) throw new Error('MONGO_URL is required');
  const client = await connect(url);
  const db = client.db(process.env.MONGO_DB ?? 'rule_run_desk');
  if (process.env.MONGO_RESET !== '0') await db.dropDatabase();
  const svc = new Service(db);
  await svc.init();
  setInterval(() => void svc.sweep().catch(() => undefined), 10 * 60_000).unref();
  const port = Number(process.env.PORT ?? 8080);
  createApp(svc).listen(port, '0.0.0.0', () => console.log(`rule-run-desk listening on ${port}`));
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
