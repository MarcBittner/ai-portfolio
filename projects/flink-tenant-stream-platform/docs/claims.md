# Claims

Run on 24 December 2026 with the printed commands, on JDK 21 with the compiler set to release 17, with Chromium for the page and curl for the API.

- "**The failure and the restore are real Flink.**" | src/main/java/platform/ReplayableLogSource.java:97 | default drill: failed at event 1750, restored at event 1300 from a checkpoint, one restore. The restore point changes from run to run
- "**The drill checks the answer, not only the restart.**" | src/main/java/platform/TenantJob.java:101 | drills with a failure after event 500, 1000, 1500 and 2000, and for a second team, matched the clean run each time. JUnit crashedJobRestoresFromCheckpointAndMatchesTheCleanRun passes
- "**Replayed windows overwrite their row.**" | src/main/java/platform/TenantJob.java:147 | compared sink writes with rows in the drill result
- "A default drill wrote 52 times into 48 rows." | src/main/java/platform/TenantJob.java:99 | read in the drill result on the page. The number of writes depends on the checkpoint that was used
- "**Waiting longer has a visible price.**" | src/main/java/platform/Slo.java:12 | bound 1: 226 late events and completeness PAGE. Bound 40: 0 late events, freshness 50 s and PAGE. JUnit aWiderWatermarkBoundDropsFewerEvents passes
- "With a bound of 1 second, completeness was 92.47%." | src/main/java/platform/Slo.java:10 | read in the drill result for the first team
- "**A request is checked before it gets Terraform.**" | src/main/java/platform/Onboarding.java:41 | the default request was blocked with three reasons and no Terraform, the corrected one was approved. JUnit onboardingBlocksUnsafeRequestsAndRendersApprovedOnes passes

## Not run

- Every step on the live address https://flink-tenant-platform-demo.tanglement.dev: the network policy of the session that wrote this refuses the host. The steps were walked in Chromium against the same code running locally.
- `terraform validate` on the module, which `ci.sh` runs in a container, and `docker build`: no Docker daemon in that session. The README prints neither.

## Pictures

- `docs/main.webp` and `docs/after.webp` are pending. A script adds them later.

## Unsure

- Nothing left. The older statement that saving the highest event time keeps a finished window from being rewritten was removed. A scratch copy without that value still matched the clean run in three drills.
