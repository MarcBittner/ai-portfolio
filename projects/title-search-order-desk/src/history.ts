import type { Client } from "@temporalio/client";

/** The workflow's own event history, as Temporal recorded it, reduced to the steps a person reads. */
export async function history(client: Client, workflowId: string): Promise<string[]> {
  const h = await client.workflow.getHandle(workflowId).fetchHistory();
  const out: string[] = [];
  const NAMES: Record<number, string> = {};
  for (const e of h.events ?? []) {
    const id = Number(e.eventId);
    if (e.activityTaskScheduledEventAttributes) {
      NAMES[id] = e.activityTaskScheduledEventAttributes.activityType?.name ?? "";
    }
    const started = e.activityTaskStartedEventAttributes;
    const done = e.activityTaskCompletedEventAttributes;
    const failed = e.activityTaskFailedEventAttributes;
    const name = (ref: unknown) => NAMES[Number(ref)] ?? "activity";
    if (e.workflowExecutionStartedEventAttributes) out.push("workflow started");
    if (started && (started.attempt ?? 1) > 1) out.push(`${name(started.scheduledEventId)} took ${started.attempt} attempts`);
    if (done && !["setStatus", "note"].includes(name(done.scheduledEventId))) out.push(`${name(done.scheduledEventId)} completed`);
    if (failed) out.push(`${name(failed.scheduledEventId)} failed: ${failed.failure?.applicationFailureInfo?.type ?? "error"}`);
    if (e.timerStartedEventAttributes) out.push(`timer started (${e.timerStartedEventAttributes.startToFireTimeout?.seconds} s)`);
    if (e.timerFiredEventAttributes) out.push("timer fired");
    const signal = e.workflowExecutionSignaledEventAttributes;
    if (signal) out.push(`signal ${signal.signalName}`);
    if (e.workflowExecutionCompletedEventAttributes) out.push("workflow completed");
    if (e.workflowExecutionTerminatedEventAttributes) out.push("workflow terminated");
  }
  return out;
}
