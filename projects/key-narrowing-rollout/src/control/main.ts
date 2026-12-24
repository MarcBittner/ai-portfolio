import { createHash } from "node:crypto";
import pg from "pg";
import { appUrl, migrate, pool as connect } from "../db.ts";
import { env, gatewayUrls, onStop } from "../env.ts";
import { ensureTemplate } from "./orgs.ts";
import { createControl } from "./server.ts";

const owner = env("DATABASE_URL"), port = Number(env("PORT", "8080"));
const seedOnly = process.argv.includes("--seed");
await migrate(owner);
const app = connect(appUrl(owner), 1);
if (await ensureTemplate(app)) console.log("90 days of history made with a fast clock");
await app.end();

if (!seedOnly) {
  // The keys of the visitors come from the demo secret. With another secret their organisations are of no use.
  const demoSecret = env("DEMO_SECRET"), hash = createHash("sha256").update(demoSecret).digest("hex"), c = new pg.Client({ connectionString: owner });
  await c.connect();
  if ((await c.query("select value from meta where name = 'secret'")).rows[0]?.value !== hash) {
    await c.query("delete from org where id <> 'template'");
    await c.query("insert into meta values ('secret', $1) on conflict (name) do update set value = $1", [hash]);
  }
  await c.end();
  const control = await createControl({ databaseUrl: appUrl(owner), gateways: gatewayUrls(), internalToken: env("INTERNAL_TOKEN"), demoSecret, port, webDir: env("WEB_DIR", "dist/web") });
  await control.app.listen({ host: "0.0.0.0", port });
  console.log(`control on ${port}`);
  onStop(() => control.stop());
}
