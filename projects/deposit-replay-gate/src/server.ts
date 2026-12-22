import { MongoClient } from 'mongodb';
import { createApp } from './app.ts';

async function connect() {
  const url = process.env.MONGO_URL ?? 'mongodb://127.0.0.1:27017/replay_gate';
  for (let i = 0; ; i++) {
    try {
      return await new MongoClient(url, { serverSelectionTimeoutMS: 1000 }).connect();
    } catch (e) {
      if (i > 60) throw e;
    }
  }
}

const app = await createApp((await connect()).db());
const port = Number(process.env.PORT ?? 8080);
app.listen(port, () => console.log(`listening on ${port}`));
