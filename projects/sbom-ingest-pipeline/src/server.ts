import { buildApp } from './app.js';
import { connect } from './store.js';
import { startWorkers } from './worker.js';

const store = await connect(process.env.MONGO_URL ?? 'mongodb://127.0.0.1:27017', process.env.MONGO_DB ?? 'sbom');
const { app, demo } = buildApp(store);
await demo.reset();
const stop = startWorkers(store, Number(process.env.WORKERS ?? 4));
await app.listen({ port: Number(process.env.PORT ?? 8080), host: '0.0.0.0' });

for (const signal of ['SIGINT', 'SIGTERM'] as const) {
  process.on(signal, () => {
    void (async () => {
      await app.close();
      await stop();
      await store.client.close();
      process.exit(0);
    })();
  });
}
