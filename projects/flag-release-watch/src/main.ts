import { join, resolve } from "node:path";
import { Demo } from "./demo";
import { createApp, streamUrl } from "./server";

const demo = new Demo();
demo.reset();
const server = createApp(demo, resolve(join(__dirname, "..", "web")));
server.listen(Number(process.env.PORT ?? 8080), "0.0.0.0", () => {
  demo.start(streamUrl(server));
  console.log(`listening on ${streamUrl(server).replace("/api/stream", "")}`);
});

process.on("SIGTERM", () => process.exit(0));
