import { app } from "./app";
import { migrate } from "./db";
import { seed } from "./seed";

async function main() {
  await migrate();
  await seed();
  const port = Number(process.env.PORT ?? 8080);
  app().listen(port, "0.0.0.0", () => console.log(`listening on ${port}`));
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
