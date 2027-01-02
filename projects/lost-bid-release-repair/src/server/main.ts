import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { play } from '../core/view.js';
import { app } from './app.js';
import { openStore } from './store.js';

const port = Number(process.env.PORT || 8080);
const store = openStore(process.env.DB_FILE || join(tmpdir(), 'lost-bid-release-repair.db'));
// Both choices are played before the first visitor asks.
for (const split of ['bidders', 'houses'] as const) store.logBids(play(split).run);

const server = app(store, fileURLToPath(new URL('../../web', import.meta.url)));
server.listen(port, () => console.log(`listening on ${port}`));
for (const signal of ['SIGTERM', 'SIGINT'] as const) process.on(signal, () => process.exit(0));
