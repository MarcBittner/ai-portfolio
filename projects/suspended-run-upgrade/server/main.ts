import { build } from "./app.js";
import { connect } from "./store.js";

const app = await build(connect());
app.enableShutdownHooks();
await app.listen(Number(process.env.PORT ?? 8080), "0.0.0.0");
