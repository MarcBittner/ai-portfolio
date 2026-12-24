import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import * as grpc from "@grpc/grpc-js";
import { loadSync } from "@grpc/proto-loader";
import { newApplication, oldApplication, type NewApplication, type OldApplication } from "../shared/model";
import type { Workspace, Workspaces } from "./workspaces";

const PROTO = process.env.PROTO_ROOT ?? fileURLToPath(new URL("../../proto", import.meta.url));
const load = (file: string) =>
  grpc.loadPackageDefinition(loadSync(`${PROTO}/${file}`, { keepCase: true, enums: String, defaults: true })) as any;

const text = (file: string) => readFileSync(`${PROTO}/${file}`, "utf8");

export const contracts = {
  v1: load("accounts_v1.proto").accounts.v1,
  v2: load("accounts_v2.proto").accounts.v2,
  text: { v1: text("accounts_v1.proto"), v2: text("accounts_v2.proto") },
};

class Refusal extends Error {
  constructor(readonly code: grpc.status, message: string) {
    super(message);
  }
}

type Handler = (workspace: Workspace, request: any, metadata: grpc.Metadata) => unknown;

function serve(workspaces: Workspaces, handlers: Record<string, Handler>): grpc.UntypedServiceImplementation {
  return Object.fromEntries(
    Object.entries(handlers).map(([name, handler]) => [
      name,
      async (call: grpc.ServerUnaryCall<unknown, unknown>, done: grpc.sendUnaryData<unknown>) => {
        try {
          done(null, await handler(workspaces.get(String(call.metadata.get("workspace")[0] ?? "")), call.request, call.metadata));
        } catch (error) {
          const refusal = error instanceof Refusal ? error : new Refusal(grpc.status.INTERNAL, "unexpected error");
          if (refusal !== error) console.error(error);
          done({ code: refusal.code, details: refusal.message });
        }
      },
    ]),
  );
}

const { NOT_FOUND, ABORTED, FAILED_PRECONDITION, ALREADY_EXISTS, INVALID_ARGUMENT } = grpc.status;

function oldOf(workspace: Workspace, id: string): OldApplication {
  const found = workspace.old.get(id);
  if (!found) throw new Refusal(NOT_FOUND, "There is no such application on the old API.");
  return found;
}

function putOld(workspace: Workspace, app: OldApplication) {
  workspace.old.set(app.id, app);
  workspace.oldHistory.set(`${app.id}@${app.revision}`, app);
  return app;
}

const v1Handlers: Record<string, Handler> = {
  List: (workspace, { partner }) => ({ applications: [...workspace.old.values()].filter((app) => app.partner === partner) }),
  Get: (workspace, { id, revision }) => {
    if (!revision) return oldOf(workspace, id);
    const found = workspace.oldHistory.get(`${id}@${revision}`);
    if (!found) throw new Refusal(NOT_FOUND, "There is no such revision.");
    return found;
  },
  FindByCheck: (workspace, { reference }) => {
    const found = [...workspace.old.values()].find((app) => app.people.some((person) => person.check?.reference === reference));
    if (!found) throw new Refusal(NOT_FOUND, "No application has a check with this reference.");
    return found;
  },
  Add: (workspace, request) => {
    const app = oldApplication.parse(request);
    if (workspace.old.has(app.id)) throw new Refusal(ALREADY_EXISTS, `There is already an application ${app.id}.`);
    if (workspace.old.size >= 40) throw new Refusal(FAILED_PRECONDITION, "This sample holds 40 applications at most. Reset the sample data first.");
    return putOld(workspace, { ...app, revision: 1 });
  },
  Save: (workspace, { application, expected_revision }) => {
    const current = oldOf(workspace, application.id);
    if (current.status === "LOCKED") throw new Refusal(FAILED_PRECONDITION, "This application is being moved. Your saved answers are safe.");
    if (current.status === "MOVED") throw new Refusal(FAILED_PRECONDITION, "This application has moved to the new form.");
    if (current.revision !== expected_revision) throw new Refusal(ABORTED, "Someone else saved this application first.");
    const next = oldApplication.safeParse({ ...application, moved_to: "", revision: current.revision + 1 });
    if (!next.success) throw new Refusal(INVALID_ARGUMENT, next.error.issues[0]!.message);
    return putOld(workspace, next.data);
  },
  Lock: (workspace, { id, expected_revision }) => {
    const current = oldOf(workspace, id);
    if (current.revision !== expected_revision) throw new Refusal(ABORTED, "The customer saved after this was reviewed.");
    // Locking twice is allowed: that is how an interrupted move is taken up again.
    if (current.status !== "IN_PROGRESS" && current.status !== "LOCKED") throw new Refusal(FAILED_PRECONDITION, `It is ${current.status.toLowerCase()} already.`);
    const locked: OldApplication = { ...current, status: "LOCKED" };
    workspace.old.set(id, locked);
    return locked;
  },
  Unlock: (workspace, { id }) => {
    const current = oldOf(workspace, id);
    if (current.status !== "LOCKED") return current;
    const open: OldApplication = { ...current, status: "IN_PROGRESS" };
    workspace.old.set(id, open);
    return open;
  },
  Close: (workspace, { id, moved_to }) => {
    const current = oldOf(workspace, id);
    if (current.status === "MOVED" && current.moved_to === moved_to) return current;
    if (current.status !== "LOCKED") throw new Refusal(FAILED_PRECONDITION, "Lock it before closing it.");
    const closed: OldApplication = { ...current, status: "MOVED", moved_to };
    workspace.old.set(id, closed);
    return closed;
  },
  Reopen: (workspace, { id }) => {
    const current = oldOf(workspace, id);
    if (current.status !== "MOVED") throw new Refusal(FAILED_PRECONDITION, "It has not been moved.");
    // A new revision gives a later move a new idempotency key.
    return putOld(workspace, { ...current, status: "IN_PROGRESS", moved_to: "", revision: current.revision + 1 });
  },
};

function newOf(workspace: Workspace, id: string): NewApplication {
  const found = workspace.next.get(id);
  if (!found) throw new Refusal(NOT_FOUND, "There is no such application on the new API.");
  return found;
}

const v2Handlers = (answerDelayMs: number): Record<string, Handler> => ({
  Create: async (workspace, request, metadata) => {
    if (!request.idempotency_key || !request.application?.prior_id) throw new Refusal(INVALID_ARGUMENT, "A key and a prior application are needed.");
    const body = JSON.stringify(request.application);
    const made = workspace.keys.get(request.idempotency_key);
    if (made) {
      if (made.body !== body) throw new Refusal(ALREADY_EXISTS, "This key was used for a different application.");
      return { application: newOf(workspace, made.id), already_existed: true };
    }
    const taken = [...workspace.next.values()].some((app) => app.prior_id === request.application.prior_id && app.status !== "WITHDRAWN");
    if (taken) throw new Refusal(ALREADY_EXISTS, "This application was already moved.");
    const id = `acct-${7001 + workspace.counter++}`;
    const app: NewApplication = { ...newApplication.parse(request.application), id, revision: 1, status: "OPEN" };
    workspace.next.set(id, app);
    workspace.keys.set(request.idempotency_key, { id, body });
    // The rehearsal: the record is written, the answer comes after the caller has given up.
    if (metadata.get("rehearse")[0] === "lose-answer") await new Promise((resolve) => setTimeout(resolve, answerDelayMs));
    return { application: app, already_existed: false };
  },
  Get: (workspace, { id }) => newOf(workspace, id),
  Save: (workspace, { application, expected_revision }) => {
    const current = newOf(workspace, application.id);
    if (current.status !== "OPEN") throw new Refusal(FAILED_PRECONDITION, `This application is ${current.status.toLowerCase()} and cannot be changed.`);
    if (current.revision !== expected_revision) throw new Refusal(ABORTED, "This application was changed in another window.");
    const next: NewApplication = { ...newApplication.parse(application), revision: current.revision + 1 };
    workspace.next.set(next.id, next);
    return next;
  },
  Withdraw: (workspace, { id }) => {
    const current = newOf(workspace, id);
    if (current.revision !== 1 || current.status !== "OPEN")
      throw new Refusal(FAILED_PRECONDITION, `Moving back would lose what was added since: ${current.added.join(", ")}.`);
    const next: NewApplication = { ...current, status: "WITHDRAWN" };
    workspace.next.set(id, next);
    return next;
  },
});

/** Both account services on one local port. The web server knows them only by their contracts. */
export async function startServices(workspaces: Workspaces, answerDelayMs: number): Promise<{ target: string; server: grpc.Server }> {
  const server = new grpc.Server();
  server.addService(contracts.v1.BusinessApplications.service, serve(workspaces, v1Handlers));
  server.addService(contracts.v2.BusinessAccounts.service, serve(workspaces, v2Handlers(answerDelayMs)));
  const port = await new Promise<number>((resolve, reject) =>
    server.bindAsync("127.0.0.1:0", grpc.ServerCredentials.createInsecure(), (error, bound) => (error ? reject(error) : resolve(bound))),
  );
  return { target: `127.0.0.1:${port}`, server };
}
