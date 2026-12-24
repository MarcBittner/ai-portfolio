import { nightState, resetNight } from "@/pipeline/night.ts";
import { Problem, db, jsonBody, route } from "@/server/http.ts";

export const POST = route(async (req: Request) => {
  const { action, restart } = await jsonBody(req);
  switch (action) {
    case "start": await resetNight(db(), { start: true }); break;
    case "reset": await resetNight(db(), { start: false }); break;
    case "kill": {
      const { rows } = await db().query("select pid from worker where ended_at is null order by id desc limit 1");
      if (!rows[0]) throw new Problem(409, "A new worker is just starting. Try again in a second.");
      try { process.kill(rows[0].pid, "SIGKILL"); } catch { throw new Problem(409, "This worker has already ended."); }
      return { killed: rows[0].pid };
    }
    case "writer-down": {
      const s = await nightState(db());
      // With no run going, there is nobody the outage could hit: start a new night with the writer down from 4:00.
      if (restart || !s?.started || s.finished) await resetNight(db(), { start: true, writerDown: true });
      else await db().query("update night set writer_down = true where id = 1");
      break;
    }
    default: throw new Problem(422, "Unknown action.");
  }
  return { ok: true };
});
