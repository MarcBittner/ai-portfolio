import { randomBytes } from 'node:crypto';
import { join } from 'node:path';
import { Checkout } from './checkout';
import { connect } from './db';
import { server } from './http';

async function main(): Promise<void> {
  const url = process.env.DATABASE_URL;
  if (!url) throw new Error('DATABASE_URL is not set');
  const pool = await connect(url);
  const checkout = new Checkout(pool, process.env.WEBHOOK_SECRET || randomBytes(32).toString('hex'));
  if (!(await checkout.board()).orders.length) await checkout.reset();
  const port = Number(process.env.PORT || 8080);
  server(checkout, join(__dirname, '../public')).listen(port, () => console.log(`listening on ${port}`));
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
