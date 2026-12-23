import { createApp } from "./app";
import { connect } from "./db";

async function main() {
  const db = await connect(process.env.DATABASE_URL ?? "postgresql://localhost/postgres");
  const port = Number(process.env.PORT ?? 8080);
  createApp(db).listen(port, () => console.log(`listening on ${port}`));
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
