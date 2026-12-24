import { execFileSync, spawnSync } from "node:child_process";
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { buildEstate } from "./estate";
import { a, config, estate } from "./fixture";
import { addressProblems, movesFile, mondayFile, quote, rightsScript, target, weekendDate } from "./pack";
import type { Waves } from "./rules";

const pwsh = process.env.PWSH ?? "pwsh";
const hasPwsh = spawnSync(pwsh, ["-NoProfile", "-c", "1"]).status === 0;
const T = { domain: "example.onmicrosoft.us", firstFriday: "2027-02-05" };

const e = estate("ana bo cy shop:Shared", "ana>shop:FullAccess+SendAs:60 bo>shop:SendOnBehalf:5 cy>ana:Calendar:30", {
  members: `Group,Member\nteam@a.example,${a("cy")}`,
  permissions: `${a("shop")},team@a.example,FullAccess,False,False`,
});
const c = config({ weekends: 2 });
const w: Waves = { [a("ana")]: 1, [a("shop")]: 1, [a("bo")]: 2, [a("cy")]: 2 };

describe("dates and addresses", () => {
  it("counts weekends from the first Friday, across a month end", () => expect(weekendDate("2027-02-05", 5)).toBe("2027-03-05"));
  it("maps to the target domain only when there are two tenants", () => {
    expect(target("ana@a.example", "separate", T.domain)).toBe("ana@example.onmicrosoft.us");
    expect(target("ana@a.example", "hybrid", T.domain)).toBe("ana@a.example");
  });
  it("finds two mailboxes that would land on one address", () => {
    const f = estate("ana@a.example ana@b.example", "");
    expect(addressProblems(f, "separate", T.domain)[0]).toContain("ana@example.onmicrosoft.us");
    expect(addressProblems(f, "hybrid", T.domain)).toEqual([]);
  });
});

describe("the files for a weekend", () => {
  it("lists the moves in the column each tool expects", () => {
    expect(movesFile(e, c, w, 1, T)).toMatch(/^SourceAddress,TargetAddress.*\r\nana@a.example,ana@example.onmicrosoft.us/);
    expect(movesFile(e, config({ path: "hybrid" }), w, 2, T)).toBe("EmailAddress\r\nbo@a.example\r\ncy@a.example\r\n");
  });
  it("grants a right only once both ends are there", () => {
    const one = rightsScript(e, c, w, 1, T), two = rightsScript(e, c, w, 2, T);
    expect(one).toContain("Add-MailboxPermission -Identity 'shop@example.onmicrosoft.us' -User 'ana@example.onmicrosoft.us'");
    expect(one).toContain("Add-RecipientPermission -Identity 'shop@example.onmicrosoft.us' -Trustee 'ana@example.onmicrosoft.us'");
    expect(one).not.toContain("bo@");
    expect(two).toContain("Set-Mailbox -Identity 'shop@example.onmicrosoft.us' -GrantSendOnBehalfTo @{Add='bo@example.onmicrosoft.us'}");
    expect(two).toContain("Add-MailboxFolderPermission -Identity 'ana@example.onmicrosoft.us:\\Calendar' -User 'cy@example.onmicrosoft.us' -AccessRights Editor");
  });
  it("creates a group before it is used and adds each member on arrival", () => {
    const one = rightsScript(e, c, w, 1, T), two = rightsScript(e, c, w, 2, T);
    expect(one.indexOf("New-DistributionGroup")).toBeLessThan(one.indexOf("-User 'team@example.onmicrosoft.us'"));
    expect(two).toContain("Add-DistributionGroupMember -Identity 'team@example.onmicrosoft.us' -Member 'cy@example.onmicrosoft.us'");
  });
  it("hybrid: adds Send As in the cloud as soon as one side moves, and nothing else", () => {
    const h = config({ path: "hybrid" });
    const split = { ...w, [a("shop")]: 2 };
    const one = rightsScript(e, h, split, 1, T);
    expect(one).toContain("Add-RecipientPermission -Identity 'shop@a.example' -Trustee 'ana@a.example'");
    expect(one).not.toContain("Add-MailboxPermission");
    expect(rightsScript(e, h, split, 2, T)).not.toContain("Add-RecipientPermission -Identity");
  });
  it("over the whole sample, gives every right back exactly once", () => {
    const read = (n: string) => readFileSync(new URL(`../sample/${n}.csv`, import.meta.url), "utf8");
    const s = buildEstate({ mailboxes: read("mailboxes"), permissions: read("permissions"), members: read("members"), usage: read("usage") });
    const waves = Object.fromEntries(s.mailboxes.map((m) => [m.address, m.fileWave!]));
    const all = [1, 2, 3, 4, 5].map((k) => rightsScript(s, config({ weekends: 5 }), waves, k, T)).join("\n");
    const lines = all.split("\n").filter((l) => /^Step .*(-AccessRights|-GrantSendOnBehalfTo)/.test(l) && !l.includes("-Deny"));
    expect(lines).toHaveLength(s.grants.length);
    expect(new Set(lines).size).toBe(lines.length);
    expect(all).toContain("svc-journal@aerofab.example");
  });
  it("tells the help desk who stops, until when", () => {
    expect(mondayFile(e, c, w, 1, T)).toContain(`bo,${a("bo")},shop,Cannot send on behalf of it,2027-02-15,5`);
  });
  it("quotes what PowerShell treats as a quote, curly ones too", () => {
    expect(quote("O'Neil")).toBe("'O''Neil'");
    expect(quote("x\u2019; Remove-Mailbox y #")).toBe("'x\u2019\u2019; Remove-Mailbox y #'");
    expect(quote("a\nb")).toBe("'a b'");
  });
});

describe.skipIf(!hasPwsh)("in a real PowerShell, with stand-ins for the Exchange cmdlets", () => {
  const run = (script: string, stubs: string, args = "", after = "") => {
    const dir = mkdtempSync(join(tmpdir(), "pack-"));
    writeFileSync(join(dir, "s.ps1"), "\uFEFF" + script);
    writeFileSync(join(dir, "main.ps1"), `\uFEFF${stubs}\n. '${join(dir, "s.ps1")}' ${args}\n${after}`);
    return { dir, out: execFileSync(pwsh, ["-NoProfile", "-File", join(dir, "main.ps1")], { encoding: "utf8", cwd: dir }) };
  };
  const STUBS = `
    $global:log = [Collections.Generic.List[string]]::new()
    function Get-DistributionGroup { [CmdletBinding()] param($Identity) }
    function New-DistributionGroup { param($Name,$PrimarySmtpAddress,$Type) $global:log.Add("group $PrimarySmtpAddress") }
    function Add-DistributionGroupMember { [CmdletBinding()] param($Identity,$Member) throw "The recipient is already a member of the group" }
    function Add-MailboxPermission { [CmdletBinding()] param($Identity,$User,$AccessRights,$InheritanceType,[switch]$Deny) if ($User -like 'team*') { throw 'boom' }; $global:log.Add("full $User") }
    function Add-RecipientPermission { [CmdletBinding(SupportsShouldProcess)] param($Identity,$Trustee,$AccessRights) $global:log.Add("sendas $Trustee") }
    function Add-MailboxFolderPermission { [CmdletBinding()] param($Identity,$User,$AccessRights) $global:log.Add("cal $User") }
    function Set-Mailbox { [CmdletBinding()] param($Identity,$GrantSendOnBehalfTo) $global:log.Add("behalf $($GrantSendOnBehalfTo.Add)") }`;
  it("carries on past one failed grant and reports it", () => {
    const { out } = run(rightsScript(e, c, w, 1, T), STUBS, "", "$global:log");
    expect(out).toContain("FAILED");
    expect(out).toContain("boom");
    expect(out).toContain("sendas ana@example.onmicrosoft.us");
    expect(out).toMatch(/1 failed/);
  });
  it("treats an existing member as done, so a second run is safe", () => {
    expect(run(rightsScript(e, c, w, 2, T), STUBS).out).toMatch(/0 failed/);
  });
  it("changes nothing with -WhatIf", () => {
    expect(run(rightsScript(e, c, w, 1, T), STUBS, "-WhatIf", "\"count $($global:log.Count)\"").out).toContain("count 0");
  });
  it("the collector writes files this page can read", () => {
    const collector = readFileSync(new URL("../../public/collect-mailbox-rights.ps1", import.meta.url), "utf8").replace(/^\uFEFF/, "");
    const stubs = `
      function Get-Mailbox { [CmdletBinding()] param($ResultSize,$RecipientTypeDetails)
        [pscustomobject]@{ PrimarySmtpAddress='ana@a.example'; DisplayName="Ana O'Neil"; RecipientTypeDetails='UserMailbox'; ExchangeGuid='1'; DistinguishedName='d1'; GrantSendOnBehalfTo=@() }
        [pscustomobject]@{ PrimarySmtpAddress='shop@a.example'; DisplayName='Shop, main'; RecipientTypeDetails='SharedMailbox'; ExchangeGuid='2'; DistinguishedName='d2'; GrantSendOnBehalfTo=@('Ana') } }
      function Get-User { [CmdletBinding()] param($Identity) [pscustomobject]@{ Department='Sales' } }
      function Get-MailboxStatistics { [CmdletBinding()] param($Identity) [pscustomobject]@{ TotalItemSize='1.5 GB (1,610,612,736 bytes)' } }
      function Get-MailboxFolderStatistics { [CmdletBinding()] param($Identity,[switch]$IncludeAnalysis,$FolderScope) if ($FolderScope) { [pscustomobject]@{ FolderType='Calendar'; Name='Kalender' } } else { [pscustomobject]@{ TopSubjectSize='212 MB (222,298,112 bytes)' } } }
      function Get-MailboxPermission { [CmdletBinding()] param($Identity) if ($Identity -eq 'shop@a.example') { [pscustomobject]@{ User='ana@a.example'; AccessRights=@('FullAccess'); IsInherited=$false; Deny=$false } } }
      function Get-RecipientPermission { [CmdletBinding()] param($Identity) if ($Identity -eq 'shop@a.example') { [pscustomobject]@{ Trustee='team@a.example'; AccessRights=@('SendAs'); IsInherited=$false; AccessControlType='Allow' } } }
      function Get-MailboxFolderPermission { [CmdletBinding()] param($Identity) }
      function Get-Recipient { [CmdletBinding()] param($Identity,$ResultSize)
        if ($Identity -like 'team*') { [pscustomobject]@{ PrimarySmtpAddress='team@a.example'; RecipientTypeDetails='MailUniversalSecurityGroup' } } elseif ($Identity -like 'shop*') { [pscustomobject]@{ PrimarySmtpAddress='shop@a.example'; RecipientTypeDetails='SharedMailbox' } } else { [pscustomobject]@{ PrimarySmtpAddress='ana@a.example'; RecipientTypeDetails='UserMailbox' } } }
      function Get-DistributionGroupMember { [CmdletBinding()] param($Identity,$ResultSize) [pscustomobject]@{ PrimarySmtpAddress='ana@a.example'; RecipientTypeDetails='UserMailbox' } }
      $global:auditCalls = 0
      function Search-UnifiedAuditLog { [CmdletBinding()] param($StartDate,$EndDate,$Operations,$SessionId,$SessionCommand,$ResultSize)
        if ($global:auditCalls++ -gt 0) { return }
        foreach ($d in '2027-01-04T10:00:00','2027-01-04T15:00:00','2027-01-05T09:00:00') {
          [pscustomobject]@{ AuditData = (@{ LogonType=2; MailboxOwnerUPN='shop@a.example'; UserId='ana@a.example'; CreationTime=$d } | ConvertTo-Json) } }
        [pscustomobject]@{ AuditData = (@{ LogonType=0; MailboxOwnerUPN='ana@a.example'; UserId='ana@a.example'; CreationTime='2027-01-04T10:00:00' } | ConvertTo-Json) } }`;
    const { dir } = run(collector, stubs, "-OutDir out");
    const read = (n: string) => readFileSync(join(dir, "out", `${n}.csv`), "utf8");
    const got = buildEstate({ mailboxes: read("mailboxes"), permissions: read("permissions"), members: read("members"), usage: read("usage") });
    expect(got.mailboxes[1]).toMatchObject({ name: "Shop, main", kind: "Shared", sizeGB: 1.5, largestItemMB: 212, department: "Sales" });
    expect(got.links).toHaveLength(1);
    expect(got.links[0].days).toBe(2);
    expect([...got.links[0].rights].sort()).toEqual(["FullAccess", "SendAs", "SendOnBehalf"]);
  });
});
