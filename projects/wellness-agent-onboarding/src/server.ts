import { makeServer } from './app.ts';

const port = Number(process.env.PORT ?? 8080);
const server = makeServer();
server.listen(port, () => console.log(`listening on ${port}`));
process.on('SIGTERM', () => process.exit(0));
