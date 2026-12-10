import { createApp } from "./app";

const port = Number(process.env.PORT ?? 8080);
const app = createApp();
app.set("trust proxy", true);
const server = app.listen(port, () => console.log(JSON.stringify({ msg: "listening", port })));
process.on("SIGTERM", () => server.close(() => process.exit(0)));
