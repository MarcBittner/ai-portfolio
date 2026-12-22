import { bad, body } from "../../../lib/http";
import { rush } from "../../../lib/sales";

// One rush at a time keeps the small demo machine responsive for everyone else.
let queue: Promise<unknown> = Promise.resolve();

export async function POST(req: Request) {
  const { mode } = await body(req);
  if (mode !== "safe" && mode !== "naive") return bad("mode");
  const run = queue.then(() => rush(mode));
  queue = run.catch(() => {});
  return Response.json(await run);
}
