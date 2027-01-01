import { describe, expect, it } from "vitest";
import { applyTicket, confirm, playWeek } from "./apply";
import { checkWork } from "./check";
import { buildModel, chain, outcome, TOGETHER } from "./graph";
import { InputError, parseFiles, type FileName, type Files, type Ticket } from "./parse";
import { makePlan } from "./plan";
import { SAMPLE, SAMPLE_HOURS, SAMPLE_MONDAY } from "./sample";

type Json = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
const edit = (name: FileName, change: (v: Json) => void, files: Files = SAMPLE): Files => {
  const v = JSON.parse(files[name]);
  change(v);
  return { ...files, [name]: JSON.stringify(v) };
};
const swap = (name: FileName, a: string, b: string, files: Files = SAMPLE): Files => {
  expect(files[name]).toContain(a);
  return { ...files, [name]: files[name].replace(a, b) };
};
const routes = (f: Files) => outcome(buildModel(parseFiles(f)), new Set()).routes.map((r) => `${r.door} > ${r.store}`);
const group = (v: Json, id: string) => v.SecurityGroups.find((g: Json) => g.GroupId === id);
const role = (v: Json, name: string) => v.RoleDetailList.find((r: Json) => r.RoleName === name);
const ticket = (kind: Ticket["kind"], ...targets: string[]): Ticket => ({ id: "T", title: "T", kind, targets, team: "SRE", owner: "x", hours: 1, score: 1, due: "2027-01-15", status: "open", doneAt: "" });

describe("routes in files the reader brings", () => {
  it("finds a route again when one rule of the office-only machine is opened, and the 9.8 then matters", () => {
    const f = edit("security-groups.json", (v) => { group(v, "sg-batch").IpPermissions[0].UserIdGroupPairs = [{ GroupId: "sg-docs" }]; });
    expect(routes(f)).toContain("docs-1 > Project database");
  });
  it("needs both the login and the network to read a database", () => {
    const f = edit("security-groups.json", (v) => { group(v, "sg-reports-db").IpPermissions = [{ IpProtocol: "tcp", FromPort: 5432, ToPort: 5432, UserIdGroupPairs: [{ GroupId: "sg-docs" }] }]; });
    // The analyst has the login, the help page machine has the network: only an outsider with both gets in.
    expect(routes(f)).toContain(`${TOGETHER} > Reporting database`);
    const m = buildModel(parseFiles(f));
    const steps = chain(m, { door: TOGETHER, store: "Reporting database" }).map((s) => s.text).join(" ");
    expect(steps).toContain("contract-analyst");
    expect(steps).toContain("docs-1");
  });
  it("does not reach a machine over IPv6 that has no IPv6 address", () => {
    const v6Only = (v: Json) => { group(v, "sg-build").IpPermissions[0].IpRanges = []; };
    const f = edit("security-groups.json", v6Only);
    expect(routes(f)).toContain("build-1 > Project database");
    expect(routes(edit("instances.json", (v) => { v.Reservations[0].Instances[3].NetworkInterfaces = []; }, f))).not.toContain("build-1 > Project database");
  });
  it("sees the internet written as two halves", () => {
    const f = edit("security-groups.json", (v) => { group(v, "sg-build").IpPermissions[0].Ipv6Ranges = []; group(v, "sg-build").IpPermissions[0].IpRanges = [{ CidrIp: "0.0.0.0/1" }, { CidrIp: "128.0.0.0/1" }]; });
    expect(routes(f)).toContain("build-1 > Project database");
  });
  it("follows a role that may rewrite its own rights, unless a boundary holds it", () => {
    const grow = (v: Json) => role(v, "docs").RolePolicyList.push({ PolicyName: "Self", PolicyDocument: { Statement: [{ Effect: "Allow", Action: "iam:PutRolePolicy", Resource: "*" }] } });
    expect(routes(edit("iam.json", grow))).toContain("docs-1 > Nightly backups");
    expect(routes(edit("iam.json", (v) => { grow(v); role(v, "docs").PermissionsBoundary = { PermissionsBoundaryArn: "arn:aws:iam::111122223333:policy/HelpPagesRead" }; }))).not.toContain("docs-1 > Nightly backups");
  });
  it("marks a route it could only find by assuming the worst", () => {
    const f = edit("iam.json", (v) => { v.Policies.find((p: Json) => p.PolicyName === "SupportDeskRead").PolicyVersionList[0].Document.Statement[0].Condition = { IpAddress: { "aws:SourceIp": "198.51.100.0/24" } }; });
    const m = buildModel(parseFiles(f));
    expect(chain(m, { door: "support-desk", store: "Support attachments" }).flatMap((s) => s.assumed).join()).toContain("aws:SourceIp");
  });
  it("lists what it could not judge", () => {
    const f = edit("iam.json", (v) => { v.Policies = v.Policies.filter((p: Json) => p.PolicyName !== "ReportsDbLogin"); });
    expect(parseFiles(f).notes.join()).toContain("ReportsDbLogin");
    expect(parseFiles(swap("tickets.csv", "sg-build:8080", "sg-bulid:8080")).notes.join()).toContain("sg-bulid:8080");
  });
});

describe("closing one port", () => {
  const range = edit("security-groups.json", (v) => { Object.assign(group(v, "sg-build").IpPermissions[0], { FromPort: 8000, ToPort: 9000 }); });
  const rules = (f: Files) => parseFiles(f).rules.get("sg-build")!.map((r) => [r.from, r.to]);
  it("leaves the ports around it open, as the ticket says nothing about them", () => {
    expect(rules(applyTicket(range, ticket("close-port", "sg-build:8080"), "2027-01-15"))).toEqual([[8000, 8079], [8081, 9000]]);
  });
  it("keeps what colleagues inside need", () => {
    const f = edit("security-groups.json", (v) => { group(v, "sg-build").IpPermissions[0].UserIdGroupPairs = [{ GroupId: "sg-app" }]; });
    const r = parseFiles(applyTicket(f, ticket("close-port", "sg-build:8080"), "2027-01-15")).rules.get("sg-build")!;
    expect(r).toHaveLength(1);
    expect(r[0].groups).toEqual(["sg-app"]);
  });
});

describe("a policy that also holds a deny", () => {
  it("is caught by the second count on the edited files", () => {
    // NoBackupRead is the only thing between app-1 and the backups.
    const f = swap("tickets.csv", "role/render/LegacySupportRead", "role/app/NoBackupRead");
    const w = parseFiles(f), m = buildModel(w);
    const p = makePlan(w, m, { Engineering: 0, SRE: 3, IT: 0 }, { "SEC-217": "must" }, SAMPLE_MONDAY);
    expect(outcome(m, new Set(["SEC-217"])).stores).not.toContain("Nightly backups");
    expect(outcome(buildModel(parseFiles(applyTicket(f, p.chosen[0], "2027-01-15"))), new Set()).stores).toContain("Nightly backups");
  });
  it("agrees with the plan on the sample", () => {
    const w = parseFiles(SAMPLE), m = buildModel(w);
    const p = makePlan(w, m, SAMPLE_HOURS, {}, SAMPLE_MONDAY);
    expect(confirm(SAMPLE, p.chosen, SAMPLE_MONDAY)).toBe(p.after.customers);
  });
});

describe("the check", () => {
  const before = parseFiles(SAMPLE);
  const say = (f: Files, id: string) => checkWork(parseFiles(f), before).items.find((x) => x.ticket.id === id)!;
  const done = (id: string) => ({ ...SAMPLE, "tickets.csv": SAMPLE["tickets.csv"].split("\n").map((l) => (l.startsWith(id) ? l.replace(",open,", ",done,2027-01-14") : l)).join("\n") });
  it("sees each kind of ticket that only says done", () => {
    expect(say(done("SEC-206"), "SEC-206")).toMatchObject({ state: "open", evidence: expect.stringContaining("still attached") });
    expect(say(done("SEC-211"), "SEC-211")).toMatchObject({ state: "open", evidence: expect.stringContaining("mfa_active") });
    expect(say(done("SEC-195"), "SEC-195").state).toBe("unproven");
    expect(say({ ...done("SEC-195"), "scan.csv": SAMPLE["scan.csv"].replace("build-1,2027-01-10", "build-1,2027-01-15") }, "SEC-195").state).toBe("open");
  });
  it("does not count a scan of the same day as proof", () => {
    expect(say({ ...done("SEC-195"), "scan.csv": SAMPLE["scan.csv"].replace(/build-1,.*\n/, "build-1,2027-01-14,,,,,\n") }, "SEC-195").state).toBe("unproven");
  });
  it("does not accept a finding that vanished because the machine is no longer scanned", () => {
    expect(say({ ...done("SEC-195"), "scan.csv": SAMPLE["scan.csv"].replace(/build-1,.*\n/, "") }, "SEC-195").state).toBe("unproven");
  });
  it("looks at each machine when one finding number is on several", () => {
    // Scanners often give one number to the same flaw on many machines.
    const both = { ...SAMPLE, "scan.csv": SAMPLE["scan.csv"].replace("F-131", "F-130"), "tickets.csv": SAMPLE["tickets.csv"].replace("F-130;F-131,Engineering,Documents team,10,8.1,2027-01-27,open,", "F-130,Engineering,Documents team,10,8.1,2027-01-27,done,2027-01-14") };
    const old = parseFiles(both);
    const one = { ...both, "scan.csv": both["scan.csv"].replace(/render-1,.*\n/, "render-1,2027-01-15,,,,,\n").replace(/render-2,.*\n/, "") };
    const verdict = (f: Files) => checkWork(parseFiles(f), old).items[0];
    expect(verdict(one)).toMatchObject({ state: "unproven", evidence: expect.stringContaining("render-2") });
    const fixed = applyTicket(both, old.tickets.find((x) => x.id === "SEC-192")!, "2027-01-15");
    expect(verdict(fixed).state).toBe("proven");
    expect(parseFiles(fixed).notes).toEqual([]);
  });
  it("leaves only the two planned traps half done", () => {
    const w = parseFiles(SAMPLE);
    const p = makePlan(w, buildModel(w), SAMPLE_HOURS, {}, SAMPLE_MONDAY);
    const r = checkWork(parseFiles(playWeek(SAMPLE, p.chosen, SAMPLE_MONDAY)), w);
    expect(r.items.filter((x) => x.state !== "proven").map((x) => x.ticket.id)).toEqual(["SEC-192", "SEC-203"]);
  });
});

describe("wrong files", () => {
  const fails = (f: Files, message: RegExp) => {
    try { parseFiles(f); } catch (e) { expect(e).toBeInstanceOf(InputError); expect((e as Error).message).toMatch(message); return; }
    throw new Error("was accepted");
  };
  it("says what is wrong and where", () => {
    fails({ ...SAMPLE, "iam.json": "{" }, /not valid JSON/);
    fails({ ...SAMPLE, "iam.json": "[]" }, /"Policies" is missing/);
    fails({ ...SAMPLE, "instances.json": '{"Reservations":[null]}' }, /Entry 1/);
    fails({ ...SAMPLE, "tickets.csv": "" }, /Missing: ticket/);
    fails(swap("tickets.csv", ",12,9.8", ",twelve,9.8"), /Row 2: hours must be a number.*twelve/);
    fails(swap("tickets.csv", "close-port", "close"), /kind must be one of/);
    fails(swap("customer-data.csv", "Aircraft:23", "Aircraft"), /group:number/);
    fails(swap("customer-data.csv", "Support attachments,arn:aws:s3:::support-attachments,Machinery:96", "Support attachments,arn:aws:s3:::support-attachments,Machinery:9"), /one number/);
    fails({ ...SAMPLE, "scan.csv": "x".repeat(2_000_001) }, /over 2 MB/);
  });
  it("accepts an account with nothing in it but one store", () => {
    const f: Files = { "instances.json": '{"Reservations":[]}', "security-groups.json": '{"SecurityGroups":[]}', "load-balancers.json": '{"LoadBalancers":[]}', "databases.json": '{"DBInstances":[]}', "iam.json": '{"UserDetailList":[],"GroupDetailList":[],"RoleDetailList":[],"Policies":[]}', "credential-report.csv": "user,password_enabled,mfa_active\n", "scan.csv": "host,scanned_at,finding,port,score,gives_control,title\n", "customer-data.csv": "name,arn,customers\nA,arn:aws:s3:::a,All:5\n", "tickets.csv": "ticket,title,kind,target,team,owner,hours,score,due,status,done_at\n" };
    expect(routes(f)).toEqual([]);
  });
});

describe("many tickets", () => {
  const withTickets = (team: (i: number) => string) => {
    const more = Array.from({ length: 60 }, (_, i) => `X-${i},Patch again ${i},patch,F-13${i % 6},${team(i)},Team,${1 + (i % 5)},5,2027-01-1${i % 9},open,`).join("\n");
    const w = parseFiles({ ...SAMPLE, "tickets.csv": SAMPLE["tickets.csv"] + more + "\n" });
    return { w, m: buildModel(w) };
  };
  it("drops the ones another ticket makes needless and still tries every choice", () => {
    // Engineering can patch both renderers and the build server in 4 hours, which frees SRE for the reporting database.
    const { w, m } = withTickets(() => "Engineering");
    const p = makePlan(w, m, SAMPLE_HOURS, {}, SAMPLE_MONDAY);
    expect(p.exact).toBe(true);
    expect(p.after.customers).toBe(0);
  });
  it("says so when it can no longer try every choice, answers quickly and keeps to the hours", () => {
    const { w, m } = withTickets((i) => `Team ${i}`);
    const hours = { ...SAMPLE_HOURS, "Team 0": 5, "Team 1": 5 };
    const start = performance.now();
    const p = makePlan(w, m, hours, {}, SAMPLE_MONDAY);
    expect(performance.now() - start).toBeLessThan(5000);
    expect(p.exact).toBe(false);
    for (const [team, h] of Object.entries(p.used)) expect(h).toBeLessThanOrEqual((hours as Record<string, number>)[team] ?? 0);
    expect(p.after.customers).toBeLessThanOrEqual(81);
  });
});
