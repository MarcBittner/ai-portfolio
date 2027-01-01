import { wideV4, wideV6 } from "./net";
import { buildModel } from "./graph";
import { csv, parseFiles, toCsv, type Files, type Ticket } from "./parse";
import { addDays, exposure } from "./plan";

type Json = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any

function editJson(files: Files, name: keyof Files, edit: (v: Json) => void): Files {
  const v = JSON.parse(files[name]) as Json;
  edit(v);
  return { ...files, [name]: JSON.stringify(v, null, 2) + "\n" };
}
function editRows(files: Files, name: keyof Files, edit: (rows: string[][], col: (c: string) => number) => string[][]): Files {
  const [head, ...rows] = csv(files[name]);
  return { ...files, [name]: toCsv([head, ...edit(rows, (c) => head.indexOf(c))]) };
}

function closePort(files: Files, target: string, ipv4Only: boolean): Files {
  const cut = target.lastIndexOf(":");
  const port = Number(target.slice(cut + 1));
  return editJson(files, "security-groups.json", (v) => {
    const g = v.SecurityGroups.find((x: Json) => x.GroupId === target.slice(0, cut));
    if (!g) return;
    g.IpPermissions = g.IpPermissions.flatMap((p: Json) => {
      const any = String(p.IpProtocol) === "-1";
      if (!any && !["tcp", "6"].includes(String(p.IpProtocol))) return [p];
      const from = any ? 0 : p.FromPort ?? 0, to = any ? 65535 : p.ToPort ?? 65535;
      const v4 = (p.IpRanges ?? []) as Json[], v6 = (p.Ipv6Ranges ?? []) as Json[];
      const wide = { IpRanges: v4.filter((x) => wideV4(x.CidrIp)), Ipv6Ranges: ipv4Only ? [] : v6.filter((x) => wideV6(x.CidrIpv6)) };
      if (port < from || port > to || !(wide.IpRanges.length + wide.Ipv6Ranges.length)) return [p];
      const keep = { ...p, IpRanges: v4.filter((x) => !wide.IpRanges.includes(x)), Ipv6Ranges: v6.filter((x) => !wide.Ipv6Ranges.includes(x)) };
      const left = keep.IpRanges.length + keep.Ipv6Ranges.length + (p.UserIdGroupPairs ?? []).length + (p.PrefixListIds ?? []).length;
      // The ports around the closed one stay open to all, as the ticket only speaks of one port.
      const around = [[from, port - 1], [port + 1, to]].filter(([a, b]) => a <= b)
        .map(([a, b]) => ({ IpProtocol: "tcp", FromPort: a, ToPort: b, ...wide, UserIdGroupPairs: [], PrefixListIds: [] }));
      return [...(left ? [keep] : []), ...around];
    });
  });
}

/** Edits a copy of the files to what they say once the ticket's work is truly finished. */
export function applyTicket(files: Files, t: Ticket, scanDay: string, half = false): Files {
  let out = files;
  const targets = half && t.kind === "patch" ? t.targets.slice(0, -1) : t.targets;
  for (const target of targets) {
    if (t.kind === "close-port") out = closePort(out, target, half);
    else if (t.kind === "require-mfa") out = editRows(out, "credential-report.csv", (rows, col) =>
      rows.map((r) => (r[col("user")] === target ? r.map((c, i) => (i === col("mfa_active") ? "true" : c)) : r)));
    else if (t.kind === "detach-policy") out = editJson(out, "iam.json", (v) => {
      const [kind, ...more] = target.split("/");
      const policy = more.pop(), owner = more.join("/");
      const [people, name, inline] = ({
        role: ["RoleDetailList", "RoleName", "RolePolicyList"], user: ["UserDetailList", "UserName", "UserPolicyList"],
        group: ["GroupDetailList", "GroupName", "GroupPolicyList"],
      } as Record<string, string[]>)[kind] ?? [];
      const who = people && v[people].find((x: Json) => x[name] === owner);
      if (!who) return;
      who[inline] = (who[inline] ?? []).filter((x: Json) => x.PolicyName !== policy);
      who.AttachedManagedPolicies = (who.AttachedManagedPolicies ?? []).filter((x: Json) => x.PolicyName !== policy);
    });
    else out = editRows(out, "scan.csv", (rows, col) => {
      const hosts = [...new Set(rows.filter((r) => r[col("finding")] === target).map((r) => r[col("host")]))];
      const kept = rows.filter((r) => r[col("finding")] !== target).map((r) => (hosts.includes(r[col("host")]) ? r.map((c, i) => (i === col("scanned_at") ? scanDay : c)) : r));
      const clean = hosts.filter((h) => !kept.some((r) => r[col("host")] === h));
      return [...kept, ...clean.map((h) => rows[0].map((_, i) => (i === col("host") ? h : i === col("scanned_at") ? scanDay : "")))];
    });
  }
  return out;
}

/** Plays the week: each planned ticket is reported done on Thursday, and two are left half done on purpose. */
export function playWeek(files: Files, chosen: Ticket[], monday: string): Files {
  const groups = JSON.parse(files["security-groups.json"]).SecurityGroups as Json[];
  const bothWays = (target: string) => {
    const [id, port] = target.split(":");
    const open = (groups.find((g) => g.GroupId === id)?.IpPermissions ?? []).filter((p: Json) => Number(port) >= (p.FromPort ?? 0) && Number(port) <= (p.ToPort ?? 65535));
    return open.some((p: Json) => (p.IpRanges ?? []).some((x: Json) => wideV4(x.CidrIp))) && open.some((p: Json) => (p.Ipv6Ranges ?? []).some((x: Json) => wideV6(x.CidrIpv6)));
  };
  const half = new Set([
    chosen.find((t) => t.kind === "close-port" && t.targets.some(bothWays))?.id,
    chosen.find((t) => t.kind === "patch" && t.targets.length > 1)?.id,
  ]);
  let out = files;
  for (const t of chosen) out = applyTicket(out, t, addDays(monday, 4), half.has(t.id));
  const ids = new Set(chosen.map((t) => t.id));
  return editRows(out, "tickets.csv", (rows, col) => rows.map((r) => (ids.has(r[col("ticket")])
    ? r.map((c, i) => (i === col("status") ? "done" : i === col("done_at") ? addDays(monday, 3) : c)) : r)));
}

/** Searches again on an edited copy of the files. Returns the customers still within reach, by a second way of counting. */
export function confirm(files: Files, chosen: Ticket[], monday: string): number {
  const after = chosen.reduce((f, t) => applyTicket(f, t, addDays(monday, 4)), files);
  return exposure(buildModel(parseFiles(after)), []).customers;
}
