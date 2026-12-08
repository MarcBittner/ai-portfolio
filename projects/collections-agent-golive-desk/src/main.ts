import { createApp } from "./api/app";
import { startTemporal } from "./temporal/runtime";

void (async () => {
  const app = await createApp(await startTemporal());
  const port = Number(process.env.PORT ?? 8080);
  await app.listen(port, "0.0.0.0");
  console.log(`collections-agent-golive-desk on :${port}`);
})();
