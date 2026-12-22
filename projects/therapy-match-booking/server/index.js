import { createApp } from './app.js';

const port = Number(process.env.PORT) || 8080;
createApp({ port }).listen(port, '0.0.0.0', () => console.log(`listening on ${port}`));
