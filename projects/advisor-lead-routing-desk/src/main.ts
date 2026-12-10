import { createApp } from "./app";

createApp().then((app) => app.listen(Number(process.env.PORT ?? 8080), "0.0.0.0"));
