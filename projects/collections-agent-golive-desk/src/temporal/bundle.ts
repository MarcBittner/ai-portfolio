import { bundleWorkflowCode } from "@temporalio/worker";
import { writeFileSync } from "node:fs";
import path from "node:path";

void bundleWorkflowCode({ workflowsPath: path.join(__dirname, "workflows.js") }).then(({ code }) =>
  writeFileSync(path.join(__dirname, "workflow-bundle.js"), code));
