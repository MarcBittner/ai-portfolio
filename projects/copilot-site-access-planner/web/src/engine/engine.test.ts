import { describe, expect, it } from "vitest";
import { parseTenant, type Tenant } from "./tenant";
import { ASSUME, advise, evaluate, people, type Context, type Control } from "./plan";
import { rehearse, drift } from "./rehearse";
import { buildActions } from "./actions";

/* Six members (Ann Ben Cat Dan Eve Fay) and a guest (Gus). Team = Ann, Ben, Cat.
   Vault: Ann and Ben hold a direct grant, Cat only gets in through the everyone grant.
   /Deals has its own permissions, where "Staff" (nested, all six) can read.
   /Public has its own everyone grant on purpose; Dan reads it. */
const TINY = `
[people]
person,email,kind
Ann,ann@example.org,member
Ben,ben@example.org,member
Cat,cat@example.org,member
Dan,dan@example.org,member
Eve,eve@example.org,member
Fay,fay@example.org,member
Gus,gus@vendor.example,guest
[groups]
group,member
Team,Ann
Team,Ben
Team,Cat
Others,Dan
Others,Eve
Others,Fay
Staff,Team
Staff,Others
[sites]
site,url,kind,team,items,owner,holds_sensitive
Vault,https://x.example/sites/vault,site,Team,1000,yes,yes
[files]
site,path,list,item_id,sensitive,label,audience
Vault,/plan.docx,Documents,1,Unreleased figures,,
Vault,/Deals/bid.xlsx,Documents,2,Bid prices,,
Vault,/Public/table.xlsx,Documents,3,,,
[access]
site,scope,via,principal,role,link_id,redeemed
Vault,/,Members,Ann,Edit,,
Vault,/,Members,Ben,Edit,,
Vault,/,Visitors,Everyone except external users,Read,,
Vault,/Deals,,Team,Edit,,
Vault,/Deals,,Staff,Read,,
Vault,/Public,,Everyone except external users,Read,,
[activity]
person,site,path,days_ago
Ann,Vault,/plan.docx,2
Cat,Vault,/plan.docx,5
Dan,Vault,/Public/table.xlsx,3
Eve,Vault,/plan.docx,200
`;
const tiny = (edit: (s: string) => string = (s) => s): Tenant => {
  const r = parseTenant(edit(TINY));
  if (!r.tenant) throw new Error(r.errors.join("\n"));
  return r.tenant;
};
const ctx = (over: Partial<Context> = {}): Context => ({ wave: "Staff", days: 14, lookback: 90, assume: ASSUME, answers: {}, ...over });
const run = (t: Tenant, controls: Control[], c = ctx()) => evaluate(t, "Vault", controls, c);
const add = (section: string, row: string) => (s: string) => s.replace(new RegExp(`(\\[${section}\\]\\n[^\\n]*\\n)`), `$1${row}\n`);

describe("who Copilot answers", () => {
  it("counts the three people outside the team, through the nested group as well", () => {
    const e = run(tiny(), []);
    expect(people(e.copilotLeaks)).toEqual(["Dan", "Eve", "Fay"]);
    expect(e.copilotLeaks).toHaveLength(6);
    expect(e.copilotLeaks.find((l) => l.person === "Dan" && l.path === "/Deals/bid.xlsx")?.how).toContain("Staff");
  });

  it("only counts people in the rollout wave, but still counts who can open the file", () => {
    const e = run(tiny(), [], ctx({ wave: "Team" }));
    expect(e.copilotLeaks).toEqual([]);
    expect(people(e.openLeaks)).toEqual(["Dan", "Eve", "Fay"]);
  });

  it("an organization link reaches the people who used it, not the whole organization", () => {
    const t = tiny((s) => add("access", "Vault,/plan.docx,,Organization link,Read,L1,Fay")(
      s.replace("Vault,/,Visitors,Everyone except external users,Read,,\n", "").replace("Vault,/Deals,,Staff,Read,,\n", "")));
    const e = run(t, []);
    expect(people(e.copilotLeaks)).toEqual(["Fay"]);
    expect(e.liveLinks).toHaveLength(1);
  });

  it("a site owner with full control is not a leak", () => {
    const t = tiny(add("access", "Vault,/,Owners,Fay,Full Control,,"));
    expect(people(run(t, []).copilotLeaks)).toEqual(["Dan", "Eve"]);
  });
});

describe("what each control really does", () => {
  it("an owner is locked out by the site limit, but not by closing a side door they never used", () => {
    const t = tiny(add("access", "Vault,/,Owners,Fay,Full Control,,"));
    expect(people(run(t, ["restrict"]).cutOff)).toEqual(["Dan", "Fay"]);
    expect(run(t, ["folders"]).cutOff).toEqual([]);
  });

  it("hiding the site stops Copilot for everyone, the team included, and leaves the files open", () => {
    const e = run(tiny(), ["hide"]);
    expect(e.copilotLeaks).toEqual([]);
    expect(people(e.openLeaks)).toEqual(["Dan", "Eve", "Fay"]);
    // Dan works with the open folder. Eve and Fay never used it, so they lose nothing.
    expect(people(e.lostCopilot)).toEqual(["Ann", "Ben", "Cat", "Dan"]);
    expect(e.cutOff).toEqual([]);
  });

  it("cleaning the site level misses the folder with its own permissions, and locks out Cat", () => {
    const e = run(tiny(), ["root"]);
    expect(new Set(e.copilotLeaks.map((l) => l.path))).toEqual(new Set(["/Deals/bid.xlsx"]));
    expect(people(e.cutOff)).toEqual(["Cat"]);
  });

  it("limiting the site to its team closes both places, and cuts off Dan who reads the open folder", () => {
    const e = run(tiny(), ["restrict"]);
    expect(e.openLeaks).toEqual([]);
    expect(people(e.cutOff)).toEqual(["Dan"]);
  });

  it("labeling closes the files found today, not the one saved tomorrow", () => {
    const e = run(tiny(), ["label"]);
    expect(e.copilotLeaks).toEqual([]);
    expect(people(e.tomorrow)).toEqual(["Dan", "Eve", "Fay"]);
  });

  it("removing one entry from a SharePoint group takes it away wherever that group is used", () => {
    const t = tiny((s) => s.replace("Vault,/Public,,Everyone", "Vault,/Public,Visitors,Everyone"));
    expect(people(run(t, ["root", "grant"]).cutOff)).toEqual(["Dan"]);
  });
});

describe("a file with a sharing link has its own copy of the permissions", () => {
  const link = add("access", "Vault,/plan.docx,,Organization link,Read,L1,Fay");
  const direct = tiny((s) => link(s.replace("Vault,/,Visitors,", "Vault,/,,")));

  it("a grant removed at site level stays on the linked file", () => {
    const e = run(direct, ["root"]);
    expect(people(e.copilotLeaks.filter((l) => l.path === "/plan.docx"))).toEqual(["Dan", "Eve", "Fay"]);
  });

  it("the team is let in on the file itself, because access given at site level does not reach it", () => {
    const e = run(direct, ["grant", "root", "folders"]);
    expect(e.actions.filter((a) => a.type === "grant").map((a) => a.type === "grant" && `${a.principal} ${a.scope}`)).toContain("Team /plan.docx");
    expect([e.copilotLeaks, e.openLeaks, e.cutOff, e.liveLinks]).toEqual([[], [], [], []]);
  });

  it("an entry is taken out of a SharePoint group once, not once per place", () => {
    const e = run(tiny(link), ["grant", "root", "folders"]);
    expect(e.actions.filter((a) => a.type === "revoke" && a.grant.via === "Visitors")).toHaveLength(1);
    expect(e.cutOff).toEqual([]);
  });

  it("no next file is expected inside a file", () => {
    expect(run(direct, []).tomorrow.some((l) => l.path.startsWith("/plan.docx/"))).toBe(false);
  });
});

describe("advice", () => {
  it("puts the team in first, then removes both wide grants", () => {
    const a = advise(tiny(), "Vault", ctx());
    expect([...a.final.controls].sort()).toEqual(["folders", "grant", "root"]);
    const e = a.final;
    expect([e.copilotLeaks.length, e.tomorrow.length, e.cutOff.length, e.openLeaks.length, e.lostCopilot.length]).toEqual([0, 0, 0, 0, 0]);
    expect(a.stopgap).toBeNull();
  });

  it("limits the site instead when nobody outside the team works there", () => {
    const t = tiny((s) => s.replace("Dan,Vault,/Public/table.xlsx,3\n", ""));
    expect(advise(t, "Vault", ctx()).final.controls).toEqual(["restrict"]);
  });

  it("with three days left it hides the site now and keeps the real fix for later", () => {
    const a = advise(tiny(), "Vault", ctx({ days: 3 }));
    expect(a.stopgap?.controls).toEqual(["hide"]);
    expect(a.final.lead).toBe(5);
  });

  it("a very large site cannot be hidden in time, so three days is not possible", () => {
    const a = advise(tiny((s) => s.replace("Team,1000", "Team,600000")), "Vault", ctx({ days: 3 }));
    expect(a.stopgap).toBeNull();
    expect(a.earliest).toBe(5);
  });

  it("hiding is never offered for a OneDrive", () => {
    const a = advise(tiny((s) => s.replace("vault,site", "vault,onedrive")), "Vault", ctx({ days: 3 }));
    expect(a.stopgap).toBeNull();
    expect(run(tiny((s) => s.replace("vault,site", "vault,onedrive")), ["hide"]).copilotLeaks).toHaveLength(6);
  });

  it("a site with nothing sensitive is left alone", () => {
    const t = tiny((s) => s.replace("Unreleased figures", "").replace("Bid prices", ""));
    expect(advise(t, "Vault", ctx()).final.controls).toEqual([]);
  });

  it("asks about a person outside the team who works there, and an answer changes the advice", () => {
    const t = tiny((s) => add("activity", "Eve,Vault,/Deals/bid.xlsx,1")(s.replace("Dan,Vault,/Public/table.xlsx,3\n", "")));
    const before = advise(t, "Vault", ctx());
    expect(before.final.controls).toEqual(["restrict"]);
    expect(before.final.questions).toEqual([{ key: "Vault|/Deals|Eve", person: "Eve", scope: "/Deals", files: ["/Deals/bid.xlsx"] }]);
    const kept = advise(t, "Vault", ctx({ answers: { "Vault|/Deals|Eve": "keep" } }));
    expect(kept.final.controls).not.toContain("restrict");
    expect(kept.final.cutOff).toEqual([]);
    expect(people(kept.final.openLeaks)).toEqual([]);
  });
});

describe("rehearsal", () => {
  const plan = { Vault: ["grant", "root", "folders"] as Control[] };

  it("passes on the export it was planned on, and never locks Cat out on the way", () => {
    const r = rehearse(tiny(), tiny(), plan, ctx());
    expect(r.sites[0].result).toBe("passed");
    expect(r.sites[0].steps.every((s) => s.lockedOut.length === 0)).toBe(true);
  });

  it("the same steps in the wrong order lock Cat out and are stopped", () => {
    const t = tiny();
    const actions = buildActions(t, "Vault", plan.Vault, ctx()).reverse();
    const r = rehearse(t, t, plan, ctx(), { Vault: actions });
    expect(r.sites[0].result).toBe("rolled back");
    expect(r.sites[0].failure).toContain("Cat");
    expect(r.end).toEqual(t);
  });

  it("stops when a folder was shared after the export, and puts every permission back", () => {
    const fresh = tiny((s) => add("access", "Vault,/New,,Staff,Read,,")(add("files", "Vault,/New/late.docx,Documents,9,Bid prices,,")(s)));
    const r = rehearse(tiny(), fresh, plan, ctx());
    expect(r.sites[0].result).toBe("rolled back");
    expect(r.sites[0].failure).toContain("/New/late.docx");
    expect(r.end).toEqual(fresh);
    expect(drift(tiny(), fresh)).toHaveLength(2);
    expect(rehearse(fresh, fresh, plan, ctx()).sites[0].result).toBe("passed");
  });

  it("does not delete a link when the other checks would fail, because a link cannot be restored", () => {
    const link = add("access", "Vault,/plan.docx,,Organization link,Read,L1,Fay");
    const old = tiny(link);
    const fresh = tiny((s) => add("access", "Vault,/New,,Staff,Read,,")(add("files", "Vault,/New/late.docx,Documents,9,Bid prices,,")(link(s))));
    const r = rehearse(old, fresh, plan, ctx());
    expect(r.sites[0].result).toBe("rolled back");
    expect(r.sites[0].steps.some((s) => s.action.type === "unlink" && s.done)).toBe(false);
    const ok = rehearse(old, old, plan, ctx());
    expect(ok.sites[0].steps.at(-1)?.action.type).toBe("unlink");
    expect(ok.sites[0].result).toBe("passed");
  });
});

describe("a rehearsal cannot pass by not looking", () => {
  const two = (s: string) => add("sites", "Side,https://x.example/sites/side,site,Team,10,yes,no")(add("files", "Side,/a.docx,Documents,1,Bid prices,,")(add("access", "Side,/,,Team,Edit,,")(s)));
  const plan = { Vault: ["grant", "root", "folders"] as Control[] };
  it("reports a site the plan never touched, when it was opened after the export", () => {
    const fresh = tiny((s) => add("access", "Side,/,,Staff,Read,,")(two(s)));
    const r = rehearse(tiny(two), fresh, plan, ctx());
    expect(r.sites.map((s) => [s.site, s.result])).toEqual([["Vault", "passed"], ["Side", "not in the plan"]]);
    expect(rehearse(tiny(), fresh, plan, ctx()).sites[1].result).toBe("not in the plan");
    expect(rehearse(tiny(two), tiny(two), plan, ctx()).sites).toHaveLength(1);
  });
  it("fails when the rollout group is missing from the newer export", () => {
    const fresh = tiny((s) => s.replace(/Staff/g, "Personnel"));
    expect(rehearse(tiny(), fresh, plan, ctx()).sites[0].failure).toContain("Staff");
  });
});

describe("reading an export", () => {
  it("refuses more than a browser tab can work out", () => {
    const many = (n: number, f: (i: number) => string) => Array.from({ length: n }, (_, i) => f(i)).join("\n");
    const r = parseTenant(add("people", many(900, (i) => `P${i},p${i}@x.example,member`))(add("files", many(200, (i) => `Vault,/x${i},L,1,,,`))(TINY)));
    expect(r.errors[0]).toMatch(/100,000/);
  });
  it("names the line and the problem", () => {
    const r = parseTenant(TINY.replace("Vault,/Deals,,Staff,Read,,", "Vault,/Deals,,Stafff,Read,,").replace("Cat,Vault,/plan.docx,5", "Cat,Vault,/plan.docx,soon"));
    expect(r.tenant).toBeNull();
    expect(r.errors.some((e) => /line \d+.*Stafff/.test(e))).toBe(true);
    expect(r.errors.some((e) => /line \d+.*days_ago/.test(e))).toBe(true);
  });
  it("reports an empty paste, a missing section and a wrong header", () => {
    expect(parseTenant("").errors[0]).toMatch(/people/);
    expect(parseTenant(TINY.replace("group,member", "grp,member")).errors[0]).toMatch(/group,member/);
  });
  it("refuses an address or a login the script could not use", () => {
    expect(parseTenant(TINY.replace("sites/vault", "sites/a%ZZ")).errors[0]).toMatch(/url/);
    expect(parseTenant(TINY.replace("Ann,ann@example.org", "Ann,")).errors[0]).toMatch(/email/);
  });
  it("survives groups that contain each other", () => {
    const e = run(tiny(add("groups", "Team,Staff")), []);
    expect(e.copilotLeaks).toEqual([]);
  });
  it("reads quoted commas and Windows line ends", () => {
    const t = tiny((s) => s.replace("Unreleased figures", '"Figures, unreleased"').replace(/\n/g, "\r\n"));
    expect(t.files[0].sensitive).toBe("Figures, unreleased");
  });
});
