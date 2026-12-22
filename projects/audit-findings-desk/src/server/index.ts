import pg from "pg";
import { build } from "./app.js";
import { migrate } from "./db.js";
import { seed } from "./seed.js";

const pool = new pg.Pool({ connectionString: process.env.DATABASE_URL, max: 8 });
await migrate(pool);
if (!(await pool.query("SELECT 1 FROM users LIMIT 1")).rowCount) await seed(pool);
await build(pool).listen({ port: Number(process.env.PORT ?? 8080), host: "0.0.0.0" });
