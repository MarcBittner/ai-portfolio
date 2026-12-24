import { describe, expect, it } from "vitest";
import { parseCsv, toCsv } from "./csv";
import { buildEstate, detect, ImportError } from "./estate";
import { a, estate } from "./fixture";

const BOXES = "Address,DisplayName,Type,Department\nana@a.example,Ana,UserMailbox,Sales\nbo@a.example,Bo,UserMailbox,Sales\nshop@a.example,Shop,SharedMailbox,Sales\n";
const perms = (rows: string) => `Mailbox,Trustee,AccessRights,IsInherited,Deny\n${rows}`;

describe("reading exports", () => {
  it("reads what PowerShell 5 writes: BOM, #TYPE line, quotes, CRLF", () => {
    const t = parseCsv('\uFEFF#TYPE Selected.X\r\n"Address","DisplayName"\r\n"a@b.c","Egan, ""Bo"""\r\n');
    expect(t.rows).toHaveLength(1);
    expect(t.rows[0].get("DisplayName")).toBe('Egan, "Bo"');
  });
  it("reads semicolon files", () => expect(parseCsv("Group;Member\ng;m").rows[0].get("member")).toBe("m"));
  it("refuses an open quote", () => expect(() => parseCsv('A,B\n"x,1')).toThrow(/line 2 is never closed/));
  it("does not hand a spreadsheet a formula", () => expect(toCsv(["Name"], [["=1+1"]])).toContain("'=1+1"));
  it("tells the four files apart by their columns", () => {
    expect(detect(parseCsv(BOXES))).toBe("mailboxes");
    expect(detect(parseCsv(perms("")))).toBe("permissions");
    expect(detect(parseCsv("Group,Member\n"))).toBe("members");
    expect(detect(parseCsv("Mailbox,Delegate,DaysUsed\n"))).toBe("usage");
    expect(detect(parseCsv("Foo,Bar\n"))).toBeNull();
  });
  it("names the line of every bad row", () => {
    try {
      buildEstate({ mailboxes: `${BOXES}ana@a.example,Ana,UserMailbox,Sales\nnobody,No,UserMailbox,Sales\nx@a.example,X,MailUser,Sales`, permissions: perms("") });
      expect.unreachable();
    } catch (e) {
      const p = (e as ImportError).problems.join("|");
      expect(p).toContain("line 5: ana@a.example is listed twice");
      expect(p).toContain('line 6: "nobody"');
      expect(p).toContain('type "MailUser"');
    }
  });
});

describe("turning permissions into links", () => {
  it("merges rights on the same pair and drops the noise", () => {
    const e = buildEstate({
      mailboxes: BOXES,
      permissions: perms([
        "shop@a.example,ana@a.example,\"{FullAccess, ReadPermission}\",False,False",
        "shop@a.example,ana@a.example,SendAs,False,False",
        "shop@a.example,NT AUTHORITY\\SELF,FullAccess,False,False",
        "shop@a.example,S-1-5-21-1-2-3-1104,FullAccess,False,False",
        "shop@a.example,bo@a.example,FullAccess,True,False",
        "ana@a.example,bo@a.example,Calendar:Reviewer,False,False",
      ].join("\n")),
    });
    expect(e.links).toEqual([{ person: "ana@a.example", mailbox: "shop@a.example", rights: ["FullAccess", "SendAs"], via: [], days: null }]);
    expect(e.dropped.reduce((n, d) => n + d.count, 0)).toBe(4);
  });
  it("lets a deny cancel the grant, also one that comes through a group", () => {
    const e = estate("ana bo shop:Shared", "", {
      members: `Group,Member\ng@a.example,${a("ana")}\ng@a.example,${a("bo")}`,
      permissions: `${a("shop")},g@a.example,FullAccess,False,False\n${a("shop")},${a("bo")},FullAccess,False,True`,
    });
    expect(e.links.map((l) => l.person)).toEqual([a("ana")]);
  });
  it("opens nested groups, even when two contain each other", () => {
    const e = estate("ana bo shop:Shared", "", {
      members: `Group,Member\ng@a.example,h@a.example\nh@a.example,g@a.example\nh@a.example,${a("bo")}\ng@a.example,${a("ana")}`,
      permissions: `${a("shop")},g@a.example,FullAccess,False,False`,
    });
    expect(e.links.map((l) => l.person).sort()).toEqual([a("ana"), a("bo")]);
    expect(e.links[0].via).toEqual(["g@a.example"]);
  });
  it("sets aside a service account that opens everything", () => {
    const people = Array.from({ length: 12 }, (_, i) => `p${i}`);
    const e = estate(`${people.join(" ")} svc`, people.map((p) => `svc>${p}:FullAccess`).join(" "));
    expect(e.links).toHaveLength(0);
    expect(e.wide).toEqual([a("svc")]);
    expect(e.mailboxes.filter((m) => m.kind === "User")).toHaveLength(12);
    expect(e.mailboxes.find((m) => m.address === a("svc"))!.kind).toBe("Service");
  });
  it("does not call calendar access idle when the mail audit has no row for it", () => {
    const e = estate("ana bo cy", `ana>bo:Calendar cy>bo:FullAccess ana>cy:Calendar:12`);
    expect(e.links.map((l) => l.days)).toEqual([null, 0, 12]);
  });
});
