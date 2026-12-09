import { openDb } from "./db.ts";

const { client } = await openDb();
await Bun.write(new URL("../dist/db.tar.gz", import.meta.url), await client.dumpDataDir("gzip"));
await client.close();
