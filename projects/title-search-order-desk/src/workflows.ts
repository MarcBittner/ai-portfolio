import { ActivityFailure, condition, defineQuery, defineSignal, proxyActivities, setHandler } from "@temporalio/workflow";
import type { Activities } from "./activities.ts";
import type { Decision, WorkflowView } from "./types.ts";

export const recorderArrived = defineSignal("recorderArrived");
export const examinerDecision = defineSignal<[Decision]>("examinerDecision");
export const view = defineQuery<WorkflowView>("view");

const a = proxyActivities<Activities>({
  startToCloseTimeout: "10 seconds",
  retry: { initialInterval: "1 second", backoffCoefficient: 2, maximumAttempts: 5, nonRetryableErrorTypes: ["Rejected", "Gone"] },
});

class Cancelled extends Error {}

export async function titleSearch(orderId: string): Promise<string> {
  let arrived = false;
  let decision: Decision | undefined;
  const state: WorkflowView = { status: "searching", waitingFor: "" };
  const undo: (() => Promise<void>)[] = [];

  setHandler(recorderArrived, () => void (arrived = true));
  setHandler(examinerDecision, (d) => void (decision = d));
  setHandler(view, () => state);

  const status = async (s: string, waitingFor: WorkflowView["waitingFor"] = "") => {
    if (waitingFor) decision = undefined;
    state.status = s;
    state.waitingFor = waitingFor;
    await a.setStatus(orderId, s);
  };

  const askExaminer = async (waitingFor: "examiner" | "resend" | "recorder"): Promise<Decision> => {
    state.waitingFor = waitingFor;
    if (!(await condition(() => decision !== undefined || (waitingFor === "recorder" && arrived), "30 minutes"))) {
      throw new Cancelled("nobody answered within 30 minutes");
    }
    const d: Decision = decision ?? { action: "clear", note: "" };
    decision = undefined;
    if (d.action === "cancel") throw new Cancelled(d.note || "cancelled by the examiner");
    return d;
  };

  const searchRecorder = async () => {
    for (;;) {
      arrived = false;
      await status("searching");
      await a.requestRecorder(orderId);
      state.waitingFor = "recorder";
      if (!(await condition(() => arrived, "12 seconds"))) {
        await a.note(orderId, "durable timer fired: no recorder callback in 12 seconds");
        await a.notify(orderId, "vendor-late");
        await status("recorder late", "recorder");
        const d = await askExaminer("recorder");
        if (d.action === "resend") {
          await a.abandonRecorder(orderId);
          continue;
        }
        if (!arrived) continue;
      }
      const errors = await a.storeRecorder(orderId);
      if (!errors.length) return;
      await status("payload held", "resend");
      await a.notify(orderId, "needs-examiner");
      for (;;) if ((await askExaminer("resend")).action === "resend") break;
    }
  };

  try {
    await status("searching");
    await a.notify(orderId, "opened");
    undo.push(() => a.abandonRecorder(orderId));
    await Promise.all([searchRecorder(), a.fetchTax(orderId), a.fetchCourts(orderId)]);

    const exceptions = await a.findExceptions(orderId);
    if (exceptions.length) {
      await status("examiner review", "examiner");
      await a.notify(orderId, "needs-examiner");
      let d = await askExaminer("examiner");
      while (d.action !== "clear") d = await askExaminer("examiner");
      await a.note(orderId, `examiner cleared the exceptions: ${d.note || "no note"}`);
    }

    await status("delivering");
    undo.push(() => a.voidInvoice(orderId));
    await a.createInvoice(orderId);
    await a.deliverCommitment(orderId);
    await status("delivered");
    await a.notify(orderId, "delivered");
    return "delivered";
  } catch (err) {
    const cancelled = err instanceof Cancelled;
    if (!cancelled && !(err instanceof ActivityFailure)) throw err;
    for (const step of undo.reverse()) await step();
    const end = cancelled ? "cancelled" : "rolled back";
    await a.note(orderId, cancelled ? `order cancelled: ${(err as Error).message}` : "a step failed for good, earlier steps undone");
    await status(end);
    await a.notify(orderId, cancelled ? "cancelled" : "rolled-back");
    return end;
  }
}
