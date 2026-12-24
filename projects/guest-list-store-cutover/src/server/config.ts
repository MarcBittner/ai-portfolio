import { readFileSync } from "node:fs";
import { join } from "node:path";

const sqlDir = process.env.SQL_DIR ?? join(process.cwd(), "sql");
export const readSql = (name: string): string => readFileSync(join(sqlDir, name), "utf8");
