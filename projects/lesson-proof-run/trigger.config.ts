import { defineConfig } from "@trigger.dev/sdk";

// Not deployed here. Set TRIGGER_PROJECT_REF to the project that should run these tasks.
export default defineConfig({
  project: process.env.TRIGGER_PROJECT_REF ?? "proj_not_deployed_here",
  dirs: ["./src/trigger"],
  maxDuration: 300,
  retries: { enabledInDev: false, default: { maxAttempts: 5, minTimeoutInMs: 1_000, maxTimeoutInMs: 60_000, factor: 2, randomize: true } },
});
