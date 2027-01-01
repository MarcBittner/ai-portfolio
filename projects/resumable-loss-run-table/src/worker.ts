// A worker process: runs one visitor's task. Killing it is what "Stop it now" does.
import { DBOS } from "@dbos-inc/dbos-sdk";
import { databaseUrl, pool } from "./store.js";
import { closeDb, workflow } from "./workflow.js";

const runId = process.argv[2];

// Each task has its own executor id and version, so that a new worker recovers that task and no other.
DBOS.setConfig({
  name: "loss-run-table",
  systemDatabaseUrl: databaseUrl(),
  systemDatabasePoolSize: 3,
  executorID: runId,
  applicationVersion: `reading-${runId}`,
  logLevel: "warn",
});
await DBOS.launch();
if (runId !== "setup") {
  const db = pool(1);
  const { rows } = await db.query("SELECT plan FROM run WHERE id = $1", [runId]);
  await db.end();
  // Launch has already put a stopped task back in line. Only a task never begun is started here.
  const handle = (await DBOS.getWorkflowStatus(runId))
    ? DBOS.retrieveWorkflow(runId)
    : await DBOS.startWorkflow(workflow, { workflowID: runId })(runId, rows[0].plan);
  await handle.getResult();
}
await DBOS.shutdown();
await closeDb();
process.exit(0);
