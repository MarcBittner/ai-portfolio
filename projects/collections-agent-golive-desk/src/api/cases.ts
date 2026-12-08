import { CommandHandler, ICommandHandler, IQueryHandler, QueryHandler } from "@nestjs/cqrs";
import { Inject } from "@nestjs/common";
import type { Client } from "@temporalio/client";
import { randomUUID } from "node:crypto";
import type { CaseState } from "../agent/turn";
import { TASK_QUEUE } from "../temporal/runtime";
import { CaseInput, collectionsCase, saysUpdate, stateQuery } from "../temporal/workflows";

export const TEMPORAL = Symbol("temporal");

export class StartCall { constructor(readonly input: CaseInput) {} }
export class MemberSpeaks { constructor(readonly id: string, readonly text: string) {} }
export class GetCase { constructor(readonly id: string) {} }

async function readState(client: Client, id: string): Promise<CaseState> {
  const handle = client.workflow.getHandle(id);
  for (let i = 0; i < 600; i++) {
    const s = await handle.query(stateQuery);
    if (s) return s;
    await new Promise((r) => setTimeout(r, 150));
  }
  throw new Error("call did not open in time");
}

@CommandHandler(StartCall)
export class StartCallHandler implements ICommandHandler<StartCall> {
  constructor(@Inject(TEMPORAL) private readonly client: Client) {}
  async execute({ input }: StartCall) {
    const id = `case-${randomUUID()}`;
    await this.client.workflow.start(collectionsCase, { taskQueue: TASK_QUEUE, workflowId: id, args: [input], workflowExecutionTimeout: "15 minutes" });
    return { id, state: await readState(this.client, id) };
  }
}

@CommandHandler(MemberSpeaks)
export class MemberSpeaksHandler implements ICommandHandler<MemberSpeaks> {
  constructor(@Inject(TEMPORAL) private readonly client: Client) {}
  async execute({ id, text }: MemberSpeaks) {
    const handle = this.client.workflow.getHandle(id);
    const current = await readState(this.client, id);
    if (current.phase === "ended" || current.phase === "blocked") return { id, state: current };
    return { id, state: await handle.executeUpdate(saysUpdate, { args: [text] }) };
  }
}

@QueryHandler(GetCase)
export class GetCaseHandler implements IQueryHandler<GetCase> {
  constructor(@Inject(TEMPORAL) private readonly client: Client) {}
  async execute({ id }: GetCase) {
    const handle = this.client.workflow.getHandle(id);
    const [state, description, history] = await Promise.all([readState(this.client, id), handle.describe(), handle.fetchHistory()]);
    const events = (history.events ?? []).map((e) => {
      const kind = Object.keys(e).find((k) => k.endsWith("EventAttributes")) ?? "";
      const name = e.activityTaskScheduledEventAttributes?.activityType?.name;
      return kind.replace("EventAttributes", "").replace("workflowExecution", "workflow ").replace(/([a-z])([A-Z])/g, "$1 $2").toLowerCase() + (name ? `: ${name}` : "");
    }).filter((e) => !e.startsWith("workflow task"));
    return { id, state, status: description.status.name, events };
  }
}
