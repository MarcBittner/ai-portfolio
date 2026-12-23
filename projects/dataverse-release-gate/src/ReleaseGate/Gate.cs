using System.Text.RegularExpressions;

namespace ReleaseGate;

public static partial class Gate
{
    public static readonly string[] Targets = ["Test", "Prod"];
    public const int Checks = 10;

    [GeneratedRegex(@"https?://|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", RegexOptions.IgnoreCase)]
    private static partial Regex Literal();

    public static Review Run(Release r, string target)
    {
        var f = new List<Finding>();
        void Add(string rule, string component, string severity, string area, string problem, string fix) =>
            f.Add(new($"{rule}:{component}", severity, area, component, problem, fix));

        if (r.ExportType != "managed")
            Add("managed", r.Title, "Blocker", "ALM",
                $"Exported as an unmanaged solution, so {target} can be edited by hand and cannot be cleanly rolled back.",
                "Export as managed from the build pipeline.");
        if (r.PublisherPrefix is "new" or "cr" or "")
            Add("prefix", r.Title, "Warning", "ALM",
                "Components carry the default publisher prefix, so ownership is unclear and names can collide.",
                "Set the program publisher and its prefix before the first release.");

        foreach (var flow in r.Flows)
        {
            if (flow.Connection != "reference")
                Add("connection", flow.Name, "Blocker", "Integration",
                    "Runs on a maker's personal connection and stops when that account changes.",
                    "Use a connection reference bound to a service principal.");
            foreach (var step in flow.Steps.Where(s => Literal().IsMatch(s.Value)))
                Add("literal", $"{flow.Name} / {step.Name}", "Blocker", "Environment",
                    $"A development address or record id is typed into the step, so {target} would call development.",
                    "Replace it with an environment variable.");
        }

        foreach (var v in r.EnvironmentVariables.Where(v => !v.Values.TryGetValue(target, out var x) || string.IsNullOrWhiteSpace(x)))
            Add("envvar", v.Name, "Blocker", "Environment",
                $"No value for {target}.", $"Add the {target} value to the deployment settings file.");

        foreach (var p in r.Plugins.Where(p => p.Mode == "sync" && p.CallsExternal))
            Add("syncplugin", p.Name, "Blocker", "Integration",
                $"Calls an outside system inside the {p.Message} transaction on {p.Table}. A slow reply blocks the user's save and the sandbox stops it at two minutes.",
                "Make the step asynchronous and send the message through Azure Service Bus.");

        var tables = r.Tables.Concat(r.AlreadyInTarget).ToDictionary(t => t.Name);
        foreach (var u in r.Uses.Where(u => !tables.TryGetValue(u.Table, out var t) || !t.Columns.Contains(u.Column)))
            Add("dependency", u.Component, "Blocker", "ALM",
                $"Needs {u.Table}.{u.Column}, which is not in this solution or in {target}. The import would fail.",
                $"Add {u.Column} on {u.Table} to the solution.");

        foreach (var i in r.Integrations)
            if (tables.TryGetValue(i.UpsertTable, out var t) && t.AlternateKey is null)
                Add("altkey", t.Name, "Blocker", "Data",
                    $"{i.Name} upserts into this table without an alternate key, so a retry creates a duplicate.",
                    "Define an alternate key on the ERP identifier.");

        foreach (var role in r.Roles)
            foreach (var p in role.Privileges.Where(p => p.Action == "Delete" && p.Depth == "Organization"))
                Add("orgdelete", $"{role.Name} / {p.Table}", "Warning", "Security",
                    "Lets every holder of the role delete any record in the organization.",
                    "Lower Delete to Business Unit depth.");

        foreach (var a in r.Agents)
        {
            foreach (var name in a.Tables)
                if (tables.TryGetValue(name, out var t) && t.Sensitive.Length > 0 && !t.ColumnSecurity)
                    Add("agentdata", $"{a.Name} / {name}", "Blocker", "Responsible AI",
                        $"The Copilot agent can quote {string.Join(", ", t.Sensitive)} to anyone who asks it.",
                        "Turn on column security for those columns.");
            if (!a.HumanHandoff)
                Add("handoff", a.Name, "Warning", "Responsible AI",
                    "The agent has no route to a person when it cannot answer.", "Add a transfer-to-agent topic.");
        }

        var blockers = f.Count(x => x.Severity == "Blocker");
        var verdict = blockers > 0 ? $"Blocked for {target}" : f.Count > 0 ? $"Ready for {target} with warnings" : $"Ready for {target}";
        return new(verdict, blockers, f.Count - blockers, Checks, [.. f.OrderBy(x => x.Severity == "Blocker" ? 0 : 1)]);
    }

    public static Release Fix(Release r, string findingId, string target)
    {
        var parts = findingId.Split(':', 2);
        if (parts.Length != 2) return r;
        var (rule, c) = (parts[0], parts[1]);
        return rule switch
        {
            "managed" => r with { ExportType = "managed" },
            "prefix" => r with { PublisherPrefix = "mfg" },
            "connection" => r with { Flows = [.. r.Flows.Select(x => x.Name == c ? x with { Connection = "reference" } : x)] },
            "literal" => r with
            {
                Flows = [.. r.Flows.Select(x => x with
                {
                    Steps = [.. x.Steps.Select(s => $"{x.Name} / {s.Name}" == c ? s with { Value = "@parameters('mfg_ErpBaseUrl')" } : s)]
                })]
            },
            "envvar" => r with
            {
                EnvironmentVariables = [.. r.EnvironmentVariables.Select(v => v.Name == c
                    ? v with { Values = new(v.Values) { [target] = $"https://erp-{target.ToLowerInvariant()}.example.test" } } : v)]
            },
            "syncplugin" => r with { Plugins = [.. r.Plugins.Select(p => p.Name == c ? p with { Mode = "async" } : p)] },
            "dependency" => r with
            {
                Tables = AddColumn(r, r.Uses.Where(u => u.Component == c).ToArray())
            },
            "altkey" => r with
            {
                Tables = [.. r.Tables.Select(t => t.Name == c ? t with { AlternateKey = "mfg_erpid" } : t)],
                AlreadyInTarget = [.. r.AlreadyInTarget.Select(t => t.Name == c ? t with { AlternateKey = "mfg_erpid" } : t)]
            },
            "orgdelete" => r with
            {
                Roles = [.. r.Roles.Select(role => role with
                {
                    Privileges = [.. role.Privileges.Select(p => $"{role.Name} / {p.Table}" == c && p.Action == "Delete" ? p with { Depth = "BusinessUnit" } : p)]
                })]
            },
            "agentdata" => r with
            {
                Tables = [.. r.Tables.Select(t => c.EndsWith($"/ {t.Name}") ? t with { ColumnSecurity = true } : t)],
                AlreadyInTarget = [.. r.AlreadyInTarget.Select(t => c.EndsWith($"/ {t.Name}") ? t with { ColumnSecurity = true } : t)]
            },
            "handoff" => r with { Agents = [.. r.Agents.Select(a => a.Name == c ? a with { HumanHandoff = true } : a)] },
            _ => r
        };
    }

    private static Table[] AddColumn(Release r, Lookup[] needs)
    {
        var tables = r.Tables.ToList();
        foreach (var u in needs)
        {
            var i = tables.FindIndex(t => t.Name == u.Table);
            if (i < 0)
            {
                var existing = r.AlreadyInTarget.FirstOrDefault(t => t.Name == u.Table);
                tables.Add(new(u.Table, [.. existing?.Columns ?? [], u.Column], existing?.AlternateKey, existing?.Sensitive ?? [], existing?.ColumnSecurity ?? false));
            }
            else if (!tables[i].Columns.Contains(u.Column))
                tables[i] = tables[i] with { Columns = [.. tables[i].Columns, u.Column] };
        }
        return [.. tables];
    }

    private static string Count(int n, string word) => $"{n} {word}{(n == 1 ? "" : "s")}";

    public static string DesignRecord(Release r, string target)
    {
        var review = Run(r, target);
        var lines = new List<string>
        {
            $"# Release design review: {r.Title} to {target}",
            "",
            r.Summary,
            "",
            $"Decision: {review.Verdict} ({Count(review.Blockers, "blocker")}, {Count(review.Warnings, "warning")}, {review.ChecksRun} checks).",
            "",
            $"Solution: {r.ExportType}, publisher prefix {r.PublisherPrefix}. Tables: {string.Join(", ", r.Tables.Select(t => t.Name))}.",
            $"Integrations: {(r.Integrations.Length == 0 ? "none" : string.Join(", ", r.Integrations.Select(i => i.Name)))}.",
            "",
            "## Open items"
        };
        lines.AddRange(review.Findings.Length == 0
            ? ["None."]
            : review.Findings.Select(x => $"- [{x.Severity}] {x.Area}, {x.Component}: {x.Fix}"));
        return string.Join('\n', lines);
    }
}
