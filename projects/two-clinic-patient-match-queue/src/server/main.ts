import { buildApp } from './app.js';
import { startSystem } from './system.js';

const system = await startSystem();
const port = Number(process.env.PORT ?? 8080);
buildApp(system).listen(port, '0.0.0.0', () => console.log(`listening on ${port}`));

for (const signal of ['SIGTERM', 'SIGINT'] as const) {
  process.on(signal, () => void system.close().finally(() => process.exit(0)));
}
