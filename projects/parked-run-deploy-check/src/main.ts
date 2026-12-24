import { createApp } from './app';

const port = Number(process.env.PORT) || 8080;
createApp(port).then(() => console.log(`listening on ${port}`), (e) => { console.error(e); process.exit(1); });
