import { buildServer } from "./app";

buildServer().listen(Number(process.env.PORT ?? 8080), "0.0.0.0");
