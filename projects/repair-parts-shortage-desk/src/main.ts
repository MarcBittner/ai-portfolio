import { join } from "node:path";
import { NestFactory } from "@nestjs/core";
import type { NestExpressApplication } from "@nestjs/platform-express";
import { AppModule } from "./app";
import { connect, migrate } from "./db";
import { gatewayChat } from "./model";
import { PartsService } from "./service";

async function main() {
  const db = connect();
  await migrate(db);
  const app = await NestFactory.create<NestExpressApplication>(AppModule.with(new PartsService(db, gatewayChat)), { logger: ["error", "warn"] });
  app.useStaticAssets(join(__dirname, "..", "public"));
  const port = Number(process.env.PORT ?? 8080);
  await app.listen(port, "0.0.0.0");
  console.log(`listening on ${port}`);
}

void main();
