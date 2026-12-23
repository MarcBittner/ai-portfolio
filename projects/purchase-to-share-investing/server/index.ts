import path from 'node:path';
import { createApp, randomSecrets } from './app';
import { connect } from './db';
import { workOne } from './pipeline';

async function main() {
  const store = await connect(process.env.MONGO_URL ?? 'mongodb://127.0.0.1:27017');
  const opt = { now: () => new Date(), retryMs: 2500 };
  const app = createApp(store, opt, randomSecrets(), path.resolve('dist/web'));

  const tick = async () => {
    try {
      while (await workOne(store, opt));
    } catch (e) {
      console.error(e);
    }
    setTimeout(tick, 400);
  };
  void tick();

  const port = Number(process.env.PORT ?? 8080);
  app.listen(port, '0.0.0.0', () => console.log(`listening on ${port}`));
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
