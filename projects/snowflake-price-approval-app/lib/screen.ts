import { catalog, findUser, listRequests } from "./requests";
import { log, type Warehouse } from "./warehouse";

export async function screen(db: Warehouse, username: string) {
  const user = await findUser(db, username);
  const name = String(user.username);
  const requests = await listRequests(db, name);
  const users = db.kind === "duckdb" ? await db.query("SELECT username, full_name, role, region FROM app_user ORDER BY role, username") : [];
  return { mode: db.kind, user, users, requests, ...(await catalog(db, user.region as string | null)), log: log.slice(0, 6) };
}
