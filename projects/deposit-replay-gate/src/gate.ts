import { readFileSync } from 'node:fs';
import { MongoClient } from 'mongodb';
import type { Account } from './handler.ts';
import { replay, safeguards } from './replay.ts';

const client = new MongoClient(process.env.MONGO_URL ?? 'mongodb://127.0.0.1:27017/gate');
const guard = safeguards(JSON.parse(readFileSync(process.argv[2] ?? 'release.json', 'utf8')));
const { results, ready } = await replay(client.db().collection<Account>('accounts'), guard);
for (const r of results) console.log(`${r.pass ? 'pass' : 'FAIL'}  ${r.title}: expected ${r.expected}, got ${r.got}`);
console.log(ready ? 'release ready' : 'release blocked');
await client.close();
process.exit(ready ? 0 : 1);
