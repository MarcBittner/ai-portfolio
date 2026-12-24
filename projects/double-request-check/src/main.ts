import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { NestFactory } from "@nestjs/core";
import type { NestExpressApplication } from "@nestjs/platform-express";
import { AppModule } from "./app.js";
import { Engine } from "./engine/engine.js";

if (!process.env.DATABASE_URL) throw new Error("DATABASE_URL is not set");
const engine = await Engine.start(process.env.DATABASE_URL, Number(process.env.LANES ?? 3));
const app = await NestFactory.create<NestExpressApplication>(AppModule.with(engine), { logger: ["error", "warn"] });
const web = fileURLToPath(new URL("../web", import.meta.url));
if (existsSync(web)) app.useStaticAssets(web);
app.enableShutdownHooks();
await app.listen(Number(process.env.PORT ?? 8080), "0.0.0.0");
