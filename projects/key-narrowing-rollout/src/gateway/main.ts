import { appUrl } from "../db.ts";
import { env, gatewayUrls, onStop } from "../env.ts";
import { createGateway } from "./server.ts";

const name = env("GATEWAY");
const gateway = await createGateway({
  name, databaseUrl: appUrl(env("DATABASE_URL")), controlUrl: env("CONTROL_URL"), internalToken: env("INTERNAL_TOKEN"), maxKept: Number(env("REPORTS_KEPT", "200")),
});
const url = new URL(gatewayUrls()[name]!);
await gateway.app.listen({ host: "127.0.0.1", port: Number(url.port) });
console.log(`gateway ${name} on ${url.port}`);
onStop(() => gateway.stop());
