import { describe, expect, it } from "vitest";
import { changesWorthMaking } from "./changes";
import { cell, parseCsv, readWays, writeWays } from "./csv";
import { makePlan } from "./planner";
import { checkLog, readLog, withReports } from "./proof";
import { runbook, validAccount } from "./runbook";
import { SAMPLES } from "./sample";
import { clock, nextFriday, parseLocal, span } from "./time";

const navigator = SAMPLES[0].ways;
const FRIDAY = parseLocal("2026-03-06T17:00")!;
const HEAD = "way,kind,records,sign_in,removal,removal_minutes,session_minutes,hands_on_minutes";

describe("clock", () => {
  it("shows the day only when it is another day", () => {
    expect(clock(FRIDAY, 43)).toBe("5:43 pm");
    expect(clock(FRIDAY, 14 * 1440 + 3)).toBe("Fri, Mar 20, 5:03 pm");
    expect(clock(FRIDAY, 420)).toBe("Sat, Mar 7, 12:00 am");
  });
  it("rejects dates that do not exist", () => {
    expect(parseLocal("2026-02-30T10:00")).toBeNull();
    expect(parseLocal("soon")).toBeNull();
  });
  it("writes spans and finds Friday", () => {
    expect([span(43), span(65), span(120), span(20163)]).toEqual(["43 min", "1 h 5 min", "2 h", "14 days"]);
    expect(nextFriday(new Date(2026, 2, 4, 9))).toBe("2026-03-06T17:00");
    expect(nextFriday(new Date(2026, 2, 6, 18))).toBe("2026-03-13T17:00");
  });
});

describe("your own list", () => {
  it("survives a round trip", () => {
    const back = readWays(writeWays(navigator));
    expect(back.errors).toEqual([]);
    const name = (ways: typeof navigator, id: string | null) => ways.find((w) => w.id === id)?.name ?? null;
    const plain = (ways: typeof navigator) => ways.map(({ id: _, ...w }) => ({ ...w, closesWith: name(ways, w.closesWith) }));
    expect(plain(back.rows)).toEqual(plain(navigator));
  });
  it("asks for the number of members when nobody has counted them", () => {
    const back = readWays(writeWays(navigator.map((w) => (w.id === "rides" ? { ...w, uncounted: true } : w))));
    expect(back.errors).toEqual(["Line 8: records is empty: write 0 if no member records can be reached."]);
  });
  it("reads quotes, line breaks in cells and Windows line ends", () => {
    expect(parseCsv('a,"b, ""c""\nd"\r\n\r\ne,f').map((r) => [r.line, ...r.cells])).toEqual([[1, "a", 'b, "c"\nd'], [4, "e", "f"]]);
  });
  it("accepts a short list with only the columns it needs", () => {
    const r = readWays(`${HEAD}\nMain account,identity,0,,,,,3\nFax portal,app,50,password,,,,5`);
    expect(r.errors).toEqual([]);
    expect(makePlan(r.rows, 60, 0).lastClose).toBe(8);
  });
  it("names the line and the reason for every bad row", () => {
    const { errors } = readWays([HEAD, "Main,identity,0,,,,,3", "A,app,-5,sso,,,,5", "B,fridge,1,,,,,1", "C,app,1,,,,,5",
      "D,app,1,password,,,,", "Main,token,1,,,,,1", "E,app,1,sso,removes,,,5", "F,token,ten,,,,,1"].join("\n"));
    expect(errors.map((e) => e.slice(0, 7))).toEqual(["Line 3:", "Line 4:", "Line 5:", "Line 6:", "Line 7:", "Line 8:", "Line 9:"]);
    expect(errors[3]).toContain("nothing on this row closes it");
  });
  it("refuses single sign-on without the account behind it, and unknown parents", () => {
    expect(readWays(`${HEAD}\nA,app,1,sso,,,60,5`).errors[0]).toContain("identity");
    expect(readWays(`${HEAD},closes_with\nM,identity,0,,,,,3,\nK,token,1,,,,,5,Nowhere`).errors[0]).toContain("Nowhere");
  });
  it("refuses an empty or foreign file", () => {
    expect(readWays("").errors).toHaveLength(1);
    expect(readWays("name,email\na,b").errors[0]).toContain("way");
  });
  it("does not let a cell run as a spreadsheet formula", () => {
    expect(cell("=1+1")).toBe("'=1+1");
    expect(cell('a"b,')).toBe('"a""b,"');
    expect(cell(-20)).toBe("-20");
  });
});

describe("proof from the log", () => {
  const finishes = makePlan(navigator, 60, 2880).finishes;
  const check = (lines: string) => {
    const log = readLog(`time,way,event,outcome\n${lines}`, FRIDAY);
    expect(log.errors).toEqual([]);
    return checkLog(navigator, finishes, [], log.rows);
  };
  const verdict = (lines: string, id: string) => check(lines).verdicts.find((v) => v.wayId === id)!;

  it("finds a key that still works after its step was ticked", () => {
    const v = verdict("2026-03-06 17:17,Visit reminder export key,key deleted,removed\n2026-03-07 02:10,Visit reminder export key,read 412 rows,ok", "reminders");
    expect(v.state).toBe("used-after");
    expect(v.row!.at).toBe(550);
  });
  it("calls a way closed only when the log shows a refusal or a removal", () => {
    expect(verdict("2026-03-06 18:00,call and text line,sign-in,refused", "phone").state).toBe("closed");
    expect(verdict("2026-03-06 16:00,Call and text line,sign-in,refused", "phone").state).toBe("no-proof");
    expect(verdict("2026-03-06 18:00,Slack,sign-in,refused", "phone").state).toBe("no-proof");
  });
  it("does not take a refusal from before the closing as proof", () => {
    // The ride portal closes at 5:43 pm. A mistyped password at 5:02 pm says nothing about that.
    expect(verdict("2026-03-06 17:02,Ride booking portal,sign-in,refused", "rides").state).toBe("no-proof");
    expect(verdict("2026-03-06 17:43,Ride booking portal,sign-in,refused", "rides").state).toBe("closed");
  });
  it("gives an unseen laptop an end only when its sent wipe reports back", () => {
    const ways = SAMPLES[1].ways;
    const rows = readLog("time,way,event,outcome\n2026-03-07 08:30,Laptop with offline files,wipe finished,removed", FRIDAY).rows;
    const online = (done: Record<string, number>, r = rows) => withReports(ways, done, r).find((w) => w.id === "laptop")!.onlineIn;
    expect(online({ laptop: 9 })).toBe(930);
    expect(online({})).toBeNull();
    expect(online({ laptop: 9 }, [{ ...rows[0], outcome: "ok" }])).toBeNull();
  });
  it("reports use between leaving and closing", () => {
    const v = verdict("2026-03-06 17:12,Care record,opened chart,ok\n2026-03-06 17:43,Care record,user removed,removed", "care");
    expect(v.state).toBe("closed");
    expect(v.usedInWindow).toHaveLength(1);
  });
  it("lists a way in that is not on the list", () => {
    expect(check("2026-03-06 19:00,Old survey tool,sign-in,ok").unlisted.map((r) => r.way)).toEqual(["Old survey tool"]);
  });
  it("names bad log lines", () => {
    expect(readLog("time,way,event,outcome\nyesterday,Slack,x,ok\n2026-03-06 18:00,Slack,x,maybe", FRIDAY).errors).toHaveLength(2);
    expect(readLog("hello", FRIDAY).errors).toHaveLength(1);
  });
});

describe("runbook", () => {
  const text = (ways = navigator) => runbook(ways, makePlan(ways, 60, 2880), FRIDAY, "o'neil@example.com");
  it("follows the plan's order and quotes the account", () => {
    const t = text();
    expect(t).toContain("$user = 'o''neil@example.com'");
    expect(t.indexOf("Update-MgUser")).toBeLessThan(t.indexOf("Set-Mailbox"));
    expect(t.indexOf("Set-Mailbox")).toBeLessThan(t.indexOf("/wipe"));
  });
  it("connects before the first command and wipes company devices only", () => {
    const t = text();
    expect(t.indexOf("Connect-MgGraph")).toBeGreaterThan(0);
    expect(t.indexOf("Connect-MgGraph")).toBeLessThan(t.indexOf("Update-MgUser"));
    expect(t.indexOf("Connect-ExchangeOnline")).toBeLessThan(t.indexOf("Set-Mailbox"));
    expect(t).toContain("managedDeviceOwnerType -eq 'company'");
  });
  it("cannot be broken out of by a name on the list", () => {
    const bad = navigator.map((w) => (w.id === "phone" ? { ...w, name: "x\u2019; Remove-Item C:\\ #\nWrite-Host 'y", step: "a\nb'" } : w));
    const lines = text(bad).split("\n").filter((l) => l.includes("Remove-Item"));
    expect(lines.length).toBeGreaterThan(0);
    for (const l of lines) expect(l).toMatch(/^(#|Write-Host '([^'\u2018\u2019\u201a\u201b]|''|\u2019\u2019)*'$)/);
  });
  it("accepts only an address as the account", () => {
    expect(validAccount("a.b@example.com")).toBe(true);
    expect(validAccount("a b@example.com")).toBe(false);
    expect(validAccount("'; rm")).toBe(false);
  });
});

describe("settings to change before the next leaver", () => {
  const changes = changesWorthMaking(navigator, 60, 2880);
  it("puts the export key first: 4 min to delete it and 15 min to move the job", () => {
    expect(changes[0]).toMatchObject({ wayId: "reminders", minutesSaved: 19 });
  });
  it("shows when saving time leaves the way open for longer", () => {
    // Taking the 10 min step away: 5,200 members stay reachable until 43 instead of 13 min (+156,000 member-minutes);
    // the six later steps, 3,915 members in all, move up by 10 min (-29,150).
    const shared = changes.find((c) => c.wayId === "eligibility")!;
    expect(shared.minutesSaved).toBe(10);
    const later = (1900 + 320 + 140 + 210 + 85 + 260) * 10;
    expect(shared.recordHours).toBeCloseTo((5200 * 30 - later) / 60);
  });
});
