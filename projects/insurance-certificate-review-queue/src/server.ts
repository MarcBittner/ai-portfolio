import { app } from './app.ts';
import { connect, seed } from './store.ts';

const { db } = await connect(process.env.MONGO_URL ?? 'mongodb://127.0.0.1:27017', 'certificate_review');
await seed(db);
const port = Number(process.env.PORT ?? 8080);
app(db).listen(port, () => console.log(`listening on ${port}`));
