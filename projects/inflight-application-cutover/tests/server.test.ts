import { createServer, type Server } from "node:http";
import type { AddressInfo } from "node:net";
import { afterAll, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { createApp } from "../src/server/app";
import { EXAMPLE } from "../src/shared/paste";

let server: Server;
let stop: () => void;
let url: string;
let workspace: string;

beforeAll(async () => {
  const made = await createApp({ deadlineMs: 250 });
  stop = made.stop;
  server = createServer(made.app.callback());
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
  url = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
});
afterAll(() => {
  stop();
  server.close();
});
beforeEach(() => {
  workspace = crypto.randomUUID();
});

async function call(path: string, body?: unknown, as = workspace) {
  const response = await fetch(url + path, {
    method: body === undefined ? "GET" : "POST",
    headers: { "x-workspace": as, "content-type": "application/json" },
    body: body === undefined ? undefined : typeof body === "string" ? body : JSON.stringify(body),
  });
  return { status: response.status, body: (await response.json()) as any };
}
const plan = async (partner = "juniper", closes = "") => (await call(`/api/plan?partner=${partner}${closes && `&closes=${closes}`}`)).body.rows as any[];
const row = async (id: string) => (await plan(id.startsWith("ba-2") ? "quayside" : "juniper")).find((each) => each.old.id === id);
const move = async (id: string, rehearsal = "none", revision = 1) => (await call("/api/move", { rehearsal, items: [{ id, revision }] })).body.outcomes[0];

describe("the sample plan", () => {
  it("gives each application the advice worked out by hand", async () => {
    const short = (rows: any[]) => Object.fromEntries(rows.map(({ old, advice }) => [old.id, `${advice.verdict} ${advice.leftOld}/${advice.leftNew}`]));
    expect(short(await plan())).toEqual({
      "ba-1041": "MOVE 1/5", // C or S, Lena's share, control person, two signatures
      "ba-1052": "MOVE 0/3", // control person, new check, certificate
      "ba-1058": "MOVE 3/6", // address, control person, two checks, two signatures
      "ba-1063": "MOVE 1/3",
      "ba-1069": "FINISH 1/3",
      "ba-1070": "FINISH 0/3",
      "ba-1074": "HOLD 1/null",
      "ba-1077": "HOLD 1/3",
    });
    expect(short(await plan("quayside"))).toEqual({
      "ba-2010": "MOVE 0/5", // C or S, control person, check from 45 days ago, two signatures
      "ba-2014": "MOVE 1/5", // post office box, shares of 115%, control person, two signatures
      "ba-2019": "FINISH 1/3",
    });
  });

  it("changes its advice with the closing date", async () => {
    const dental = (await plan("juniper", "2027-01-14")).find((each) => each.old.id === "ba-1069");
    expect(dental.advice.verdict).toBe("MOVE");
    expect((await call("/api/plan?partner=juniper&closes=2027-02-31")).status).toBe(422);
  });
});

describe("moving an application", () => {
  it("leaves an application alone when the customer saved after the review, and says what changed", async () => {
    const outcome = await move("ba-1041", "customer-saves");
    expect(outcome).toMatchObject({ result: "changed", changes: ["Lena Abara, share: not given to 20%"] });
    const after = await row("ba-1041");
    expect(after.old).toMatchObject({ status: "IN_PROGRESS", revision: 2 });
    expect(after.advice.leftNew).toBe(4);
    expect(await move("ba-1041", "none", 2)).toMatchObject({ result: "moved" });
  });

  it("finishes a move whose answer was lost without making a second application", async () => {
    expect(await move("ba-1041", "answer-lost")).toMatchObject({ result: "interrupted" });
    expect((await call("/api/customer/ba-1041")).body.form).toBe("paused");
    expect((await call("/api/customer/ba-1041/old", { revision: 1, action: "sign", person: "owen" })).status).toBe(409);
    expect((await move("ba-1041")).text).toContain("already made acct-7001");
    expect((await move("ba-1052")).text).toContain("acct-7002");
    expect((await call("/api/customer/ba-1041")).body).toMatchObject({ form: "new", app: { id: "acct-7001" } });
  });

  it("makes one application when two people press Move at once", async () => {
    const both = await Promise.all([move("ba-1041"), move("ba-1041")]);
    expect(both.map((each) => each.result)).toEqual(["moved", "moved"]);
    expect((await move("ba-1052")).text).toContain("acct-7002");
  });

  it("refuses what must not be moved, whatever the screen sent", async () => {
    for (const id of ["ba-1070", "ba-1074", "ba-1077"]) expect(await move(id)).toMatchObject({ result: "refused" });
  });

  it("delivers a late provider answer to the moved application, once", async () => {
    await move("ba-1063");
    const answer = { reference: "chk-june", result: "APPROVED" };
    expect((await call("/api/provider/callback", answer)).body).toEqual({ recorded: true, application: "acct-7001" });
    expect((await call("/api/provider/callback", answer)).body.recorded).toBe(false);
    expect((await row("ba-1063")).newItems.map((item: any) => item.id)).toEqual(["control", "sign:ACCOUNT_AGREEMENT", "sign:OWNERSHIP_CERTIFICATE"]);
  });

  it("goes back until the customer has added something, and can then be moved again", async () => {
    await move("ba-1041");
    expect((await call("/api/applications/ba-1041/move-back", {})).status).toBe(200);
    expect((await call("/api/customer/ba-1041")).body).toMatchObject({ form: "old", app: { revision: 2 } });
    expect(await move("ba-1041", "none", 2)).toMatchObject({ result: "moved" });
    await call("/api/customer/ba-1041/new", { revision: 1, answers: [{ kind: "control", person: "owen" }] });
    const back = await call("/api/applications/ba-1041/move-back", {});
    expect(back.status).toBe(409);
    expect(back.body.error).toContain("the control person");
  });
});

describe("the customer's forms", () => {
  it("takes a moved application to submission, and refuses a second window", async () => {
    await move("ba-1052");
    const send = (revision: number, answers: unknown[], submit = false) => call("/api/customer/ba-1052/new", { revision, answers, submit });
    expect((await send(1, [], true)).body.error).toContain("Still open");
    const first = await send(1, [{ kind: "control", person: "priya" }]);
    expect(first.status).toBe(200);
    expect((await send(1, [{ kind: "control", person: "priya" }])).status).toBe(409);
    await send(2, [{ kind: "check", person: "priya" }]);
    const covers = JSON.stringify(["Brightwell Supply LLC", [["priya", "Priya Menon", 10000]], "Priya Menon"]);
    const done = await send(3, [{ kind: "sign", document: "OWNERSHIP_CERTIFICATE", person: "priya", typed_name: "Priya Menon", covers }], true);
    expect(done.body.app.status).toBe("SUBMITTED");
  });

  it("lets a customer finish on the old form", async () => {
    await call("/api/customer/ba-1069/old", { revision: 1, action: "sign", person: "iris" });
    expect((await call("/api/customer/ba-1069/old", { revision: 2, action: "submit" })).body.app.status).toBe("SUBMITTED");
  });
});

describe("the reader's own input", () => {
  it("adds a pasted application and carries it over", async () => {
    const { status, body } = await call("/api/applications", { partner: "juniper", application: EXAMPLE });
    expect(status).toBe(201);
    const added = await row(body.id);
    expect(added.newItems.map((item: any) => item.id)).toEqual(["share:mara", "control", "check:mara", "sign:ACCOUNT_AGREEMENT", "sign:OWNERSHIP_CERTIFICATE"]);
  });

  it("names the field that is wrong", async () => {
    const people = [{ ...EXAMPLE.people[0], ownership_percentage: 40, date_of_birth: "1987-02-30" }];
    const { status, body } = await call("/api/applications", { partner: "juniper", application: { ...EXAMPLE, people } });
    expect(status).toBe(422);
    expect(body.details.join("\n")).toMatch(/people\.0\.date_of_birth/);
    expect(body.details.join("\n")).toContain("ownership_percentage");
  });

  it("answers broken requests plainly", async () => {
    expect((await call("/api/move", "{nope")).status).toBe(400);
    expect((await call("/api/applications", { application: "x".repeat(70_000) })).status).toBe(413);
    expect((await call("/api/customer/nobody")).status).toBe(404);
    expect((await call("/api/plan?partner=juniper", undefined, "x")).status).toBe(422);
  });
});

it("keeps two visitors apart", async () => {
  await move("ba-1041");
  expect((await call("/api/customer/ba-1041", undefined, crypto.randomUUID())).body.form).toBe("old");
});
