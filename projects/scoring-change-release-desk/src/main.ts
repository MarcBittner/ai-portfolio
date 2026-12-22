import { createApp } from "./app";

createApp().listen(Number(process.env.PORT ?? 8080), "0.0.0.0");
