import type { Db } from "../pipeline/db.ts";
import { resetNight } from "../pipeline/night.ts";
import { Problem } from "./http.ts";
import { isHere } from "./visitors.ts";

export type NightAction = { action: unknown; restart?: unknown; visitor: string };

/** The four buttons that change the shared night. While a run is going they belong to the visitor who started it. */
export async function nightAction(db: Db, { action, restart, visitor }: NightAction) {
  if (!["start", "reset", "kill", "writer-down"].includes(String(action))) throw new Problem(422, "Unknown action.");
  const { rows } = await db.query("select started_at is not null and finished_at is null as running, started_by from night where id = 1");
  const night = rows[0] as { running: boolean; started_by: string | null } | undefined;
  if (night?.running && night.started_by && night.started_by !== visitor && isHere(night.started_by)) {
    throw new Problem(409, "Another visitor started this run. The buttons are yours when it ends, in about a minute.");
  }
  switch (action) {
    case "start": await resetNight(db, { start: true, by: visitor }); break;
    case "reset": await resetNight(db, { start: false }); break;
    case "kill": {
      const { rows } = await db.query("select pid from worker where ended_at is null order by id desc limit 1");
      if (!rows[0]) throw new Problem(409, "A new worker is just starting. Try again in a second.");
      try { process.kill(rows[0].pid, "SIGKILL"); } catch { throw new Problem(409, "This worker has already ended."); }
      return { killed: rows[0].pid };
    }
    case "writer-down":
      // With no run going, there is nobody the outage could hit: start a new night with the writer down from 4:00.
      if (restart || !night?.running) await resetNight(db, { start: true, writerDown: true, by: visitor });
      else await db.query("update night set writer_down = true where id = 1");
      break;
  }
  return { ok: true };
}
