import "reflect-metadata";
import { NestFactory } from "@nestjs/core";
import { NestExpressApplication } from "@nestjs/platform-express";
import { join } from "node:path";
import { AppModule, Errors } from "./api";

async function main() {
  const app = await NestFactory.create<NestExpressApplication>(AppModule, { logger: ["error", "warn", "log"] });
  app.useBodyParser("json", { limit: "20kb" });
  app.useGlobalFilters(new Errors());
  app.enableShutdownHooks();
  app.use((_req: unknown, res: { setHeader(k: string, v: string): void }, next: () => void) => {
    res.setHeader("Cache-Control", "no-store");
    next();
  });
  app.useStaticAssets(join(__dirname, "..", "..", "web", "out"));
  await app.listen(Number(process.env.PORT ?? 8080), "0.0.0.0");
}

main();
