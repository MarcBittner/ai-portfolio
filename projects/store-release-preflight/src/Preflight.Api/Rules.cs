namespace Preflight;

public enum Verdict { Ready, AtRisk, WillFail }

public record Finding(string Kind, string Text, string Breaks, bool Blocks);
public record Result(Device Device, string Os, Verdict Verdict, IReadOnlyList<Finding> Findings);
public record Wave(string Name, string When, string[] Devices);
public record Plan(string[] CloudFirst, Wave[] Waves, string[] Held, string Runbook);

public static class Rules
{
    public static bool AtLeast(string have, string need) => System.Version.Parse(have) >= System.Version.Parse(need);

    public static Result[] Check(State s) => s.Devices.Select(d => Check(s, d)).ToArray();

    public static Result Check(State s, Device d)
    {
        var f = new List<Finding>();
        var os = Servicing.Lookup(d.OsBuild, d.Edition);
        if (d.OsBuild < s.Release.MinBuild)
            f.Add(new("os-build", $"OS build {d.OsBuild} is below the minimum {s.Release.MinBuild}", "the package will not install", true));
        if (os.Ends is null)
            f.Add(new("os-unknown", "OS build is not in the servicing table", "support status is unknown", false));
        else if (os.Ends < s.AsOf)
            f.Add(new("os-end", $"{os.Name} stopped getting updates on {os.Ends:yyyy-MM-dd}", "no security fixes on a device that takes payments", false));
        foreach (var n in s.Release.Needs.Where(n => n.Roles.Contains(d.Role)))
        {
            var have = s.Services.Single(x => x.Name == n.Service).Version;
            if (!AtLeast(have, n.Minimum))
                f.Add(new("service", $"Needs {n.Service} {n.Minimum} or later; {have} is running", n.Breaks, true));
        }
        var store = s.Stores.Single(x => x.Number == d.Store);
        foreach (var k in s.Release.Settings.Where(k => k.Roles.Contains(d.Role) && !store.Settings.Contains(k.Key)))
            f.Add(new("setting", $"Store setting {k.Key} is missing", k.Breaks, true));
        if (d.FreeMb < s.Release.PackageMb)
            f.Add(new("disk", $"{d.FreeMb} MB free; the update needs {s.Release.PackageMb} MB", "the update stops halfway", true));
        var verdict = f.Any(x => x.Blocks) ? Verdict.WillFail : f.Count > 0 ? Verdict.AtRisk : Verdict.Ready;
        return new(d, os.Name, verdict, f);
    }

    public static string[] Forecast(Result[] results) => results
        .SelectMany(r => r.Findings.Where(f => f.Blocks).Select(f => (f.Breaks, r.Device)))
        .GroupBy(x => x.Breaks)
        .OrderByDescending(g => g.Count())
        .Select(g => $"{g.Count()} device(s) in {g.Select(x => x.Device.Store).Distinct().Count()} store(s): {g.Key}.")
        .ToArray();

    public static Plan BuildPlan(State s)
    {
        var results = Check(s);
        var cloud = s.Release.Needs
            .Where(n => !AtLeast(s.Services.Single(x => x.Name == n.Service).Version, n.Minimum))
            .Select(n => $"Deploy {n.Service} {n.Minimum} (rolling, one task at a time)")
            .ToArray();
        var ready = results.Where(r => r.Verdict != Verdict.WillFail && r.Device.AppVersion != s.Release.Version).ToArray();
        var stores = ready.GroupBy(r => r.Device.Store)
            .OrderByDescending(g => g.Select(r => r.Device.Role).Distinct().Count())
            .ThenByDescending(g => g.Count()).ThenBy(g => g.Key).ToArray();
        var waves = new List<Wave>();
        if (stores.Length > 0)
            waves.Add(new($"Pilot: store {stores[0].Key}", "Tonight after close", stores[0].Select(r => r.Device.Id).ToArray()));
        var rest = stores.Skip(1).SelectMany(g => g).Select(r => r.Device.Id).ToArray();
        if (rest.Length > 0)
            waves.Add(new("Fleet", "Next night, if the pilot has no new errors", rest));
        var held = results.Where(r => r.Verdict == Verdict.WillFail)
            .Select(r => $"{r.Device.Id}: {string.Join("; ", r.Findings.Where(f => f.Blocks).Select(f => f.Text))}")
            .ToArray();
        var lines = new List<string> { $"# Runbook: client {s.Release.Version}", "", "## 1. Cloud services first" };
        lines.AddRange(cloud.Length > 0 ? cloud.Select(c => $"- {c}") : ["- Nothing to deploy"]);
        lines.AddRange(["", "## 2. Client waves"]);
        lines.AddRange(waves.Select(w => $"- {w.Name} ({w.When}): {string.Join(", ", w.Devices)}"));
        lines.AddRange(["", "## 3. Held back"]);
        lines.AddRange(held.Length > 0 ? held.Select(h => $"- {h}") : ["- None"]);
        lines.AddRange(["", "## 4. Roll back if", "- Kitchen tickets or payments fail in the pilot: reinstall the previous package, leave the services as they are."]);
        return new(cloud, waves.ToArray(), held, string.Join('\n', lines));
    }
}
