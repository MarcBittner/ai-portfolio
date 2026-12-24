import { spawnSync } from "node:child_process";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { advise, ASSUME, type Context } from "./plan";
import { SAMPLE } from "./sample";
import { script } from "./script";
import { parseTenant, type Tenant } from "./tenant";

/* Runs the generated script in PowerShell with stand-ins that write down every call. Skipped where pwsh is not installed. */
const PWSH = process.env.PWSH ?? "pwsh";
const found = spawnSync(PWSH, ["-NoProfile", "-Command", "1"]).status === 0;

const STUBS = `
$global:n = 0
function Note($name, $a) { $global:n++; if ($global:n -eq $env:FAIL_AT) { throw 'access denied' }; [Console]::Out.WriteLine("CALL $name " + (($a | ForEach-Object { "$_" }) -join ' ')) }
foreach ($c in 'Set-PnPWebPermission','Set-PnPListPermission','Set-PnPListItemPermission','Set-PnPFolderPermission','Remove-PnPGroupMember','Add-PnPGroupMember','Set-SPOSite','Add-PnPFileSensitivityLabel','Remove-PnPFileSharingLink','Remove-PnPFolderSharingLink') {
  Set-Item "function:global:$c" ([scriptblock]::Create("Note '$c' \`$args"))
}
foreach ($c in 'Import-Module','Connect-SPOService','Connect-PnPOnline','Connect-IPPSSession','Get-DlpCompliancePolicy') { Set-Item "function:global:$c" { } }
function global:New-DlpCompliancePolicy { [Console]::Out.WriteLine("DLP policy $($args[3])") }
function global:New-DlpComplianceRule { [Console]::Out.WriteLine("DLP rule $($args[5])") }
function global:Get-PnPEntraIDGroup { [pscustomobject]@{ Id = "id-of-$($args[1])" } }
`;
const ctx: Context = { wave: "Analysis Divisions", days: 14, lookback: 90, assume: ASSUME, answers: {} };
const run = (t: Tenant, args = "", failAt = 0) => {
  const actions = t.sites.flatMap((s) => advise(t, s.name, ctx).final.actions);
  const dir = mkdtempSync(join(tmpdir(), "script-")), file = join(dir, "change.ps1"), start = join(dir, "start.ps1");
  writeFileSync(file, script(t, actions));
  const id = "00000000-0000-0000-0000-000000000001";
  writeFileSync(start, `${STUBS}\n& '${file}' -AdminUrl https://a.example -TenantId ${id} -ClientId ${id} -LabelIds @{ 'No Copilot' = 'L-1'; 'Confidential' = 'L-2' } ${args}`);
  const r = spawnSync(PWSH, ["-NoProfile", "-File", start], { encoding: "utf8", env: { ...process.env, FAIL_AT: String(failAt) } });
  return { calls: r.stdout.split("\n").filter((l) => l.startsWith("CALL")), out: r.stdout, err: r.stderr, actions, status: r.status };
};
const sample = parseTenant(SAMPLE).tenant!;

describe.skipIf(!found)("the change script in PowerShell", () => {
  it("changes nothing with -WhatIf", () => {
    const r = run(sample, "-WhatIf");
    expect(r.err).toBe("");
    expect(r.calls).toEqual([]);
    expect(r.out.match(/What if/g)!.length).toBeGreaterThanOrEqual(r.actions.length);
  }, 30_000);

  it("runs every step in order and blocks Copilot from the label", () => {
    const r = run(sample);
    expect(r.err).toBe("");
    expect(r.status).toBe(0);
    expect(r.calls[0]).toBe("CALL Set-PnPWebPermission -User c:0t.c|tenant|id-of-Estimates Team -AddRole Read");
    // The file with a sharing link has its own permissions, so the team is let in there too.
    expect(r.calls[1]).toBe("CALL Set-PnPListItemPermission -List Estimates -Identity 12 -User c:0t.c|tenant|id-of-Estimates Team -AddRole Read");
    expect(r.calls[2]).toContain("spo-grid-all-users/00000000-0000-0000-0000-000000000001");
    expect(r.calls.filter((c) => c.includes("Set-SPOSite"))).toHaveLength(4); // two calls for each of two limited sites
    expect(r.out).toContain('"470f2276-e011-4e9d-a6ec-20768be3a4b0"');
    expect(r.out).toContain('"L-1"');
  }, 30_000);

  it("undoes the finished steps, newest first, when the fourth one fails", () => {
    const r = run(sample, "", 4);
    expect(r.status).not.toBe(0);
    expect(r.calls.map((c) => c.split(" ")[1])).toEqual(["Set-PnPWebPermission", "Set-PnPListItemPermission", "Remove-PnPGroupMember", "Add-PnPGroupMember", "Set-PnPListItemPermission", "Set-PnPWebPermission"]);
    expect(r.calls[5]).toContain("-RemoveRole Read");
  }, 30_000);

  it("reopens a site when the limit was switched on but its group could not be added", () => {
    const at = run(sample).calls.findIndex((c) => c.includes("-AddRestrictedAccessControlGroups"));
    const r = run(sample, "", at + 1);
    expect(r.calls[at]).toContain("-ClearRestrictedAccessControl");
  }, 30_000);

  it("undoes everything with -Rollback, and does not run code hidden in a name", () => {
    const evil = "x\u2019; [Console]::Out.WriteLine(\u2018PWNED\u2019); \u2019";
    const t = parseTenant(SAMPLE.replaceAll("Estimates Visitors", evil)).tenant!;
    const r = run(t, "-Rollback");
    expect(r.err).toBe("");
    expect(r.calls.at(-1)).toContain("Set-PnPWebPermission");
    expect(r.calls.some((c) => c.startsWith("CALL Add-PnPGroupMember -Group x\u2019;"))).toBe(true);
    expect(r.out.split("\n").some((l) => l.trim() === "PWNED")).toBe(false);
  }, 30_000);
});
