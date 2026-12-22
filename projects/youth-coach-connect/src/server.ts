import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createApp } from './app';

const port = Number(process.env.PORT ?? 8080);
createApp(join(dirname(fileURLToPath(import.meta.url)), '..', 'public')).listen(port, () => console.log(`listening on ${port}`));
