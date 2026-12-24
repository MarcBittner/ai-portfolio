import { bundleWorkflowCode } from "@temporalio/worker";
import { writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const { code } = await bundleWorkflowCode({ workflowsPath: fileURLToPath(new URL("./workflows.ts", import.meta.url)) });
writeFileSync(new URL("../workflow-bundle.js", import.meta.url), code);
