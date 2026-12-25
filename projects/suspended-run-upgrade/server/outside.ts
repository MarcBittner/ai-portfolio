import { type Dict, hash } from "./resolve.js";
import type { Db } from "./store.js";
import { TOOLS } from "./tools.js";

/** One key for one action of one run. A service that gets the same key twice acts once. */
export const keyOf = (run: number, tool: string, input: Dict) => `run-${run}/${tool}/${hash(input)}`;

/** Calls a service. It commits on its own, so a worker that dies right after this has acted without having written it down. */
export async function act(db: Db, space: string, run: number, tool: string, input: Dict, at: string): Promise<Dict> {
  const output = TOOLS[tool].run(input);
  await db.query(
    `insert into outside (space, key, run, tool, input, at) values ($1, $2, $3, $4, $5, $6)
     on conflict (space, key) do update set calls = outside.calls + 1`,
    [space, keyOf(run, tool, input), run, tool, JSON.stringify(input), at],
  );
  return output;
}
