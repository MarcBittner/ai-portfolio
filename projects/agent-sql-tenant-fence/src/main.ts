import { randomBytes } from "node:crypto";
import { defaultPolicy } from "./adapters/default-policy.ts";
import { gateway } from "./adapters/gateway.ts";
import { parser } from "./adapters/parser.ts";
import { Postgres } from "./adapters/postgres.ts";
import { draftByRules } from "./adapters/rules.ts";
import { CALLERS } from "./adapters/sample.ts";
import { Runner } from "./app/run.ts";
import { buildServer } from "./http.ts";

const { DATABASE_URL, LLM_GATEWAY_URL, TOKEN_SECRET, PORT = "8080" } = process.env;
if (!DATABASE_URL) throw new Error("DATABASE_URL is not set");

const db = await Postgres.open(DATABASE_URL);
const runner = new Runner(db, parser, TOKEN_SECRET ?? randomBytes(32).toString("hex"));
const app = buildServer({ db, runner, callers: CALLERS, policy: defaultPolicy, model: LLM_GATEWAY_URL ? gateway(LLM_GATEWAY_URL) : null, rules: draftByRules });
await app.listen({ host: "0.0.0.0", port: Number(PORT) });
console.log(`listening on ${PORT}`);

for (const signal of ["SIGTERM", "SIGINT"] as const)
  process.once(signal, () => void app.close().then(() => db.close()).finally(() => process.exit(0)));
