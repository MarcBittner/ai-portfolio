import { describe, expect, it } from "vitest";
import { analyse, answer, emptyDesk, except, markSent, pick, sign, tell } from "../src/lib/desk";
import { at, desk, KIM, LEE, MAX, path, put, view } from "./helpers";

const OFF = "kim@x.example,Kim Rowe,id-1,False";
const ON = "kim@x.example,Kim Rowe,id-1,True";
const LEE_CARE = "lee,Lee Park,lee@x.example,Coordinator,Active,SSO,Yes,2026-11-09 07:00";
const MAX_CARE = "max,Max Ode,max@x.example,Coordinator,Active,SSO,Yes,2026-11-09 07:00";
const kimCare = (o: { login?: string; status?: string; role?: string; last?: string; email?: string } = {}) =>
  `krowe,Kim Rowe,${o.email ?? "kim@x.example"},${o.role ?? "Coordinator"},${o.status ?? "Active"},${o.login ?? "Password"},Yes,${o.last ?? "2026-11-06 12:00"}`;

describe("what cutting the sign-in does and does not close", () => {
  it("a password login stays open after the sign-in account is off", () => {
    const d = desk({ entra: [OFF], care: [kimCare(), LEE_CARE] });
    expect(path(d, "entra:kim@x.example")!.state).toBe("closed");
    expect(path(d, "care:krowe")!.state).toBe("open");
    expect(view(d).verdict).toBe("open");
  });
  it("a single sign-on login is only half closed: the session and the account remain", () => {
    expect(path(desk({ entra: [OFF], care: [kimCare({ login: "SSO" })] }), "care:krowe")!.state).toBe("lingering");
    expect(path(desk({ entra: [ON], care: [kimCare({ login: "SSO" })] }), "care:krowe")!.state).toBe("open");
  });
  it("the setting for the sign-in provider changes the answer", () => {
    const d = desk({ entra: [OFF], google: ["Kim,Rowe,kim@x.example,Active,2026/11/06 09:00:00"], care: [kimCare({ login: "SSO" })] });
    expect(path(d, "care:krowe")!.state).toBe("lingering");
    expect(path({ ...d, idp: "google" }, "care:krowe")!.state).toBe("open");
  });
  it("forwards and app grants live as long as the mailbox account does", () => {
    const fwd = { forwards: ["kim@x.example,True,kim.home@y.example"], grants: ["kim@x.example,c1,Mail Sync"] };
    const active = desk({ google: ["Kim,Rowe,kim@x.example,Active,"], ...fwd });
    expect(path(active, "forwards:kim@x.example")!.state).toBe("open");
    expect(path(active, "grants:kim@x.example|c1")!.state).toBe("open");
    const off = desk({ google: ["Kim,Rowe,kim@x.example,Suspended,"], ...fwd });
    expect(path(off, "forwards:kim@x.example")!.state).toBe("closed");
    expect(path(off, "grants:kim@x.example|c1")!.state).toBe("closed");
  });
  it("a status the desk does not know counts as open", () => {
    expect(path(desk({ care: [kimCare({ status: "Paused" })] }), "care:krowe")!.state).toBe("open");
  });
  it("a sign-in after the last day is flagged even when the account is off by now", () => {
    const d = desk({ care: [kimCare({ status: "Inactive", last: "2026-11-07 21:00" })] });
    expect(view(d).usedAfter.map((p) => p.id)).toEqual(["care:krowe"]);
    expect(view(desk({ care: [kimCare({ last: "2026-11-06 16:59" })] })).usedAfter).toEqual([]);
  });
});

describe("shared logins", () => {
  const login = (known: string, changed: string) => `fax,Cloud fax,${known},${changed},Yes`;
  it("open until the password is changed after the last day", () => {
    expect(path(desk({ shared: [login("kim@x.example;lee@x.example", "2026-11-01 10:00")] }), "shared:fax")!.state).toBe("open");
    expect(path(desk({ shared: [login("kim@x.example;lee@x.example", "2026-11-06 18:00")] }), "shared:fax")!.state).toBe("closed");
  });
  it("taking the name off the list without changing the password closes nothing", () => {
    const d = desk({ shared: [login("kim@x.example;lee@x.example", "2026-11-01 10:00")] });
    expect(path(put(d, "shared", [login("lee@x.example", "2026-11-01 10:00")], "2026-11-09 10:00"), "shared:fax")!.state).toBe("open");
    expect(path(put(d, "shared", [login("lee@x.example", "2026-11-09 09:30")], "2026-11-09 10:00"), "shared:fax")!.state).toBe("closed");
  });
});

describe("whose account is it", () => {
  const TWIN = "E9,Kim,,Rowe,kim.rowe2@x.example,,Active,,,,";
  it("finds an account under the personal address", () => {
    expect(path(desk({ care: [kimCare({ email: "Kim.Home@Y.example" })] }), "care:krowe")!.state).toBe("open");
  });
  it("asks when only the name fits, and never counts that as closed", () => {
    const d = desk({ hr: [KIM, LEE, TWIN], entra: [OFF], care: [kimCare({ email: "" })] });
    const p = path(d, "care:krowe")!;
    expect(p.state).toBe("ask");
    expect(p.candidates!.map((c) => c.id).sort()).toEqual(["E1", "E9"]);
    expect(view(d).verdict).toBe("unfinished");
    expect(view(d).steps.some((s) => s.paths.includes("care:krowe"))).toBe(false);
  });
  it("an old export cannot clear a name-only match, and without a staff list nobody is accused", () => {
    const d = put(desk({ entra: [OFF] }), "care", [kimCare({ email: "", status: "Inactive" })], "2026-11-06 16:00");
    expect(path(d, "care:krowe")!.state).toBe("unproven");
    expect(analyse(put(emptyDesk("own"), "care", [LEE_CARE], "2026-11-09 08:00")).leavers).toEqual([]);
  });
  it("follows the answer both ways", () => {
    const d = desk({ hr: [KIM, LEE, TWIN], entra: [OFF], care: [kimCare({ email: "" })] });
    expect(view(answer(d, "care:krowe", "E9")).verdict).toBe("closed");
    expect(view(answer(d, "care:krowe", "E1")).verdict).toBe("open");
  });
  it("an address shared by an old and a new employment belongs to the current one", () => {
    const BACK = "E7,Kim,,Rowe,kim@x.example,,Active,,,,";
    expect(path(desk({ hr: [KIM, BACK, LEE], care: [kimCare()] }), "care:krowe")).toBeUndefined();
  });
  it("lists live accounts nobody on the staff list owns, and does nothing to them without a decision", () => {
    const d = desk({ care: [LEE_CARE, "bot,Import bot,,Integration,Active,Password,No,"] });
    expect(path(d, "care:bot", "@nobody")!.state).toBe("ask");
    expect(view(d, "@nobody").steps).toEqual([]);
    expect(analyse(answer(d, "care:bot", "E2")).leavers.some((l) => l.person.id === "@nobody")).toBe(false);
    expect(view(answer(d, "care:bot", "@nobody"), "@nobody").steps.map((s) => s.act)).toEqual(["disable"]);
  });
  it("a terminated person without a last day is still checked, and reported", () => {
    const d = desk({ hr: [KIM.replace("2026-11-06 17:00", ""), LEE], care: [kimCare()] });
    expect(view(d).phase).toBe("left");
    expect(view(d).verdict).not.toBe("closed");
    expect(analyse(d).problems.join()).toMatch(/no last day/i);
  });
});

describe("what counts as proof", () => {
  const both = { entra: [OFF], care: [kimCare(), LEE_CARE, MAX_CARE] };
  it("an export older than the last day proves nothing", () => {
    const d = put(desk({ entra: [OFF] }), "care", [kimCare({ status: "Inactive" })], "2026-11-06 16:00");
    expect(path(d, "care:krowe")!.state).toBe("unproven");
    expect(view(d).steps.map((s) => s.act)).toEqual(["refresh"]);
  });
  it("a removal that was sent is not proven until a newer export shows it", () => {
    let d = markSent(desk(both), "E1");
    expect(path(d, "care:krowe")!.state).toBe("sent");
    expect(view(d).verdict).toBe("unfinished");
    d = put(d, "care", [kimCare({ status: "Inactive" }), LEE_CARE, MAX_CARE], "2026-11-09 08:30");
    expect(path(d, "care:krowe")!.state).toBe("sent");
    d = put(d, "care", [kimCare({ status: "Inactive" }), LEE_CARE, MAX_CARE], "2026-11-09 10:00");
    expect(path(d, "care:krowe")!.state).toBe("closed");
    expect(view(d).verdict).toBe("closed");
  });
  it("with real files a removal is stamped when it is marked, not when the page was last touched", () => {
    const own = { ...desk(both), mode: "own" as const };
    expect(markSent(own, "E1").actions[0].at).toBeGreaterThan(Date.now() - 86_400_000);
  });
  it("goes back to open when the newer export still shows the account", () => {
    const d = put(markSent(desk(both), "E1"), "care", both.care, "2026-11-09 10:00");
    expect(path(d, "care:krowe")!.state).toBe("open");
    expect(path(d, "care:krowe")!.why).toMatch(/still shows/);
  });
  it("a missing row is proof only when the rest of the export is there", () => {
    const d = markSent(desk(both), "E1");
    expect(path(put(d, "care", [LEE_CARE, MAX_CARE], "2026-11-09 10:00"), "care:krowe")!.state).toBe("closed");
    const partial = put(d, "care", ["zed,Zed Q,z@q.example,Billing,Active,SSO,Yes,"], "2026-11-09 10:00");
    expect(path(partial, "care:krowe")!.state).toBe("unproven");
    expect(analyse(partial).partial.care).toEqual({ missing: 2, of: 2 });
  });
  it("no accounts and no fresh sign-in export is not a clean leaver", () => {
    expect(view(desk({})).verdict).toBe("unfinished");
    expect(view(desk({ entra: ["lee@x.example,Lee Park,id-2,True"] })).verdict).toBe("closed");
  });
});

describe("order of work", () => {
  it("cuts the sign-in first and switches forwarding off before the mailbox is suspended", () => {
    const d = desk({ entra: [ON], google: ["Kim,Rowe,kim@x.example,Active,"], forwards: ["kim@x.example,True,a@y.example"],
      care: [kimCare(), LEE_CARE.replace("Coordinator", "Administrator")], shared: ["fax,Cloud fax,kim@x.example,2026-01-01,Yes"] });
    expect(view(d).steps.map((s) => s.id)).toEqual(["disable:entra", "forward:forwards", "disable:google", "disable:care", "rotate:shared"]);
  });
  const adminCase = (hr: string[], care: string[]) =>
    desk({ hr, entra: [OFF], care: [kimCare({ role: "Administrator" }), ...care] });
  it("the last administrator cannot be removed until someone else is one", () => {
    let d = adminCase([KIM, LEE, MAX], [LEE_CARE, MAX_CARE]);
    expect(view(d).steps.map((s) => [s.id, s.status])).toEqual([["promote:care", "needs-person"], ["disable:care", "waits"]]);
    d = pick(d, "E1/promote:care", "E2");
    expect(view(d).steps.map((s) => s.status)).toEqual(["ready", "ready"]);
  });
  it("another administrator who is leaving too does not count", () => {
    const maxLeaves = "E3,Max,,Ode,max@x.example,,Active,Voluntary,2026-11-20 17:00,T-3,Open";
    const care = [LEE_CARE, MAX_CARE.replace("Coordinator", "Administrator")];
    expect(view(adminCase([KIM, LEE, MAX], care)).steps.map((s) => s.act)).toEqual(["disable"]);
    const d = adminCase([KIM, LEE, maxLeaves], care);
    expect(view(d).steps.map((s) => s.act)).toEqual(["promote", "disable"]);
    const refused = view(pick(d, "E1/promote:care", "E3")).steps[0];
    expect(refused.status).toBe("needs-person");
    expect(refused.refusal).toMatch(/leaves on 20 Nov/);
  });
  it("refuses a new administrator without a second factor or without an account", () => {
    const d = adminCase([KIM, LEE, MAX], [LEE_CARE.replace("Yes", "No")]);
    expect(view(pick(d, "E1/promote:care", "E2")).steps[0].refusal).toMatch(/second factor/);
    expect(view(pick(d, "E1/promote:care", "E3")).steps[0].refusal).toMatch(/no active account/);
  });
  it("hands jobs over before a planned exit, but never lets them delay an overdue cut", () => {
    const files = { entra: [ON], jobs: ["Import,Care,kim@x.example,Yes,No referrals"] };
    expect(view(desk(files)).steps.map((s) => s.act)).toEqual(["disable", "handover"]);
    const soon = KIM.replace("2026-11-06", "2026-11-13");
    const planned = view(desk({ hr: [soon, LEE], ...files }));
    expect(planned.steps.map((s) => [s.act, s.when])).toEqual([["handover", "before"], ["disable", "at"]]);
    const fired = view(desk({ hr: [soon.replace("Voluntary", "Involuntary"), LEE], ...files }));
    expect(fired.steps.map((s) => s.act)).toEqual(["disable", "handover"]);
  });
  it("wipes a company device and only retires a personal or unstated one", () => {
    const dev = (own: string) => view(desk({ entra: [OFF], devices: [`d1,Laptop,2026-11-08 10:00,${own},managed,True,kim@x.example`] })).steps[0].act;
    expect([dev("Corporate"), dev("Personal"), dev("")]).toEqual(["wipe", "retire", "retire"]);
  });
  it("a removal the platform is holding asks who takes the visits instead of sending again", () => {
    const d = desk({ entra: [OFF], care: [kimCare({ status: "Pending: 3 open visits" }), LEE_CARE] });
    expect(path(d, "care:krowe")!.state).toBe("open");
    expect(view(d).steps.map((s) => s.act)).toEqual(["reassign"]);
  });
});

describe("exceptions and sign-off", () => {
  const laptop = (enc: string, check = "2026-11-06 10:00") =>
    desk({ entra: [OFF], devices: [`d1,HV-1,${check},Corporate,wipePending,${enc},kim@x.example`] });
  const until = at("2026-11-23");
  it("accepts an encrypted laptop that is waiting for its wipe, until the date runs out", () => {
    const r = except(laptop("True"), "E1", "devices:d1", "Courier booked", until);
    expect(view(r.desk).verdict).toBe("closed");
    expect(view({ ...r.desk, asOf: at("2026-11-24") }).verdict).toBe("unfinished");
  });
  it("refuses it for an unencrypted laptop, a live login, no reason, or more than 30 days", () => {
    expect(except(laptop("False"), "E1", "devices:d1", "x y z", until).error).toMatch(/not encrypted/);
    expect(except(laptop(""), "E1", "devices:d1", "x y z", until).error).toMatch(/not encrypted/);
    expect(except(laptop("True"), "E1", "devices:d1", " ", until).error).toMatch(/reason/);
    expect(except(laptop("True"), "E1", "devices:d1", "ok then", at("2026-12-20")).error).toMatch(/30 days/);
    const notSent = desk({ entra: [OFF], devices: ["d1,HV-1,2026-11-06 10:00,Corporate,managed,True,kim@x.example"] });
    expect(except(notSent, "E1", "devices:d1", "ok then", until).error).toMatch(/Send the wipe/);
    const live = desk({ entra: [OFF], care: [kimCare()] });
    expect(except(live, "E1", "care:krowe", "will do later", until).error).toMatch(/still open/);
  });
  it("signs only a proven leaver, and reopens when a later export shows the account live", () => {
    const open = desk({ entra: [OFF], care: [kimCare(), LEE_CARE] });
    expect(sign(open, "E1", "R. Vale").error).toBeTruthy();
    const done = put(open, "care", [kimCare({ status: "Inactive" }), LEE_CARE], "2026-11-09 08:30");
    expect(sign(done, "E1", " ").error).toMatch(/name/);
    const signed = sign(done, "E1", "R. Vale").desk;
    expect(view(signed).signed).toMatchObject({ by: "R. Vale" });
    expect(view(signed).reopened).toBe(false);
    expect(view(put(signed, "care", [kimCare(), LEE_CARE], "2026-11-10 08:00")).reopened).toBe(true);
  });
  it("use after leaving has to reach the security lead before sign-off", () => {
    const d = desk({ entra: [OFF], care: [kimCare({ status: "Inactive", last: "2026-11-08 20:00" })] });
    expect(sign(d, "E1", "R. Vale").error).toMatch(/security lead/);
    expect(sign(tell(d, "E1", true), "E1", "R. Vale").error).toBeUndefined();
  });
});
