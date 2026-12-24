import * as grpc from "@grpc/grpc-js";
import type { z } from "zod";
import { newApplication, oldApplication, type NewApplication, type OldApplication } from "../shared/model";
import { contracts } from "./services";

export class CallFailed extends Error {
  constructor(readonly code: grpc.status, message: string) {
    super(message);
  }
  /** True when the other side may or may not have done the work. */
  get outcomeUnknown() {
    return this.code === grpc.status.DEADLINE_EXCEEDED || this.code === grpc.status.UNAVAILABLE;
  }
}

/** Typed calls to both account services. Replies are parsed, so a contract change fails here and not in a screen. */
export class Accounts {
  private v1: any;
  private v2: any;
  constructor(target: string, private deadlineMs: number) {
    const credentials = grpc.credentials.createInsecure();
    // The proxy settings of the host must not catch calls to our own machine.
    const options = { "grpc.enable_http_proxy": 0 };
    this.v1 = new contracts.v1.BusinessApplications(target, credentials, options);
    this.v2 = new contracts.v2.BusinessAccounts(target, credentials, options);
  }

  private call<T>(client: any, method: string, workspace: string, request: object, read: (reply: any) => T, extra: Record<string, string> = {}): Promise<T> {
    const metadata = new grpc.Metadata();
    metadata.set("workspace", workspace);
    for (const [key, value] of Object.entries(extra)) metadata.set(key, value);
    return new Promise((resolve, reject) =>
      client[method](request, metadata, { deadline: Date.now() + this.deadlineMs }, (error: grpc.ServiceError | null, reply: any) => {
        if (error) return reject(new CallFailed(error.code, error.details));
        try {
          resolve(read(reply));
        } catch (problem) {
          reject(problem);
        }
      }),
    );
  }

  private old = (method: string, workspace: string, request: object) =>
    this.call<OldApplication>(this.v1, method, workspace, request, (reply) => parse(oldApplication, reply));
  private new = (method: string, workspace: string, request: object) =>
    this.call<NewApplication>(this.v2, method, workspace, request, (reply) => parse(newApplication, reply));

  listOld = (workspace: string, partner: string) =>
    this.call(this.v1, "List", workspace, { partner }, (reply) => (reply.applications as unknown[]).map((app) => parse(oldApplication, app)));
  getOld = (workspace: string, id: string, revision = 0) => this.old("Get", workspace, { id, revision });
  findByCheck = (workspace: string, reference: string) => this.old("FindByCheck", workspace, { reference });
  addOld = (workspace: string, app: OldApplication) => this.old("Add", workspace, app);
  saveOld = (workspace: string, application: OldApplication, expected_revision: number) => this.old("Save", workspace, { application, expected_revision });
  lock = (workspace: string, id: string, expected_revision: number) => this.old("Lock", workspace, { id, expected_revision });
  unlock = (workspace: string, id: string) => this.old("Unlock", workspace, { id });
  close = (workspace: string, id: string, moved_to: string) => this.old("Close", workspace, { id, moved_to });
  reopen = (workspace: string, id: string) => this.old("Reopen", workspace, { id });

  create = (workspace: string, idempotency_key: string, application: NewApplication, rehearse?: "lose-answer") =>
    this.call(
      this.v2,
      "Create",
      workspace,
      { idempotency_key, application },
      (reply) => ({ app: parse(newApplication, reply.application), alreadyExisted: Boolean(reply.already_existed) }),
      rehearse ? { rehearse } : {},
    );
  getNew = (workspace: string, id: string) => this.new("Get", workspace, { id });
  saveNew = (workspace: string, application: NewApplication, expected_revision: number) => this.new("Save", workspace, { application, expected_revision });
  withdraw = (workspace: string, id: string) => this.new("Withdraw", workspace, { id });
}

const parse = <S extends z.ZodType>(schema: S, value: unknown): z.infer<S> => schema.parse(value);
