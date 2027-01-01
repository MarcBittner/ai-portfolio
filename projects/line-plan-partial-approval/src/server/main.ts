import { createApp } from './app';

const port = Number(process.env.PORT ?? 8080);
const app = await createApp({
  recordings: process.env.RECORDINGS ?? 'recordings',
  web: process.env.WEB_DIST ?? 'dist/web',
});
app.listen(port, '0.0.0.0', () => console.log(`listening on ${port}`));
process.on('SIGTERM', () => process.exit(0));
