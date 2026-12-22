namespace Packager;

public record Check(string Name, bool Passed, string Detail);
public record TestResult(bool Passed, string? Failure, List<Check> Checks);

/// <summary>A simulated clean Windows device with the previous version installed. Nothing is executed.</summary>
public static class Sandbox
{
    public static TestResult Run(Release r, Package p)
    {
        var i = r.Installer;
        var checks = new List<Check>();
        TestResult Fail(string code, string name, string detail)
        {
            checks.Add(new(name, false, detail));
            return new(false, code, checks);
        }

        var before = Detects(r, p, r.PreviousVersion);
        if (before) return Fail("detects_old", "Detection is false before install", $"The rule already matches {r.PreviousVersion}, so the update would be skipped.");
        checks.Add(new("Detection is false before install", true, $"Device has {r.PreviousVersion}; rule does not match."));

        var given = p.InstallArgs.Split(' ', StringSplitOptions.RemoveEmptyEntries).ToHashSet(StringComparer.OrdinalIgnoreCase);
        var needed = i.SilentArgs.Split(' ', StringSplitOptions.RemoveEmptyEntries);
        var missing = needed.Where(a => !given.Contains(a) && !a.EndsWith("norestart", StringComparison.OrdinalIgnoreCase)).ToList();
        if (missing.Count > 0) return Fail("dialog", "Installs without any window", "The installer opened a dialog and waited for a click until the timeout.");
        checks.Add(new("Installs without any window", true, "No dialog was shown."));

        if (i.LockedBy is not null && !string.Equals(p.CloseProcess, i.LockedBy, StringComparison.OrdinalIgnoreCase))
            return Fail("in_use", "Exit code is success", $"Exit 1603: files are locked by the running process {i.LockedBy}.");
        if (i.ForcesReboot && !given.Any(a => a.EndsWith("norestart", StringComparison.OrdinalIgnoreCase)))
            return Fail("reboot", "Does not restart the device", "The installer restarted the device while a user was signed in.");
        checks.Add(new("Exit code is success", true, i.ForcesReboot ? "Exit 3010: restart pending, not forced." : "Exit 0."));

        if (!Detects(r, p, r.Version))
            return Fail("not_detected", "Detection is true after install", $"Installed, but the {p.Detection.Kind} rule does not see {r.Version}. The console would report a failed install and retry.");
        checks.Add(new("Detection is true after install", true, $"The {p.Detection.Kind} rule sees {r.Version}."));
        return new(true, null, checks);
    }

    private static bool Detects(Release r, Package p, string installed)
    {
        var i = r.Installer;
        var d = p.Detection;
        var isNew = installed == r.Version;
        return d.Kind switch
        {
            "file" => string.Equals(d.Target, i.FilePath, StringComparison.OrdinalIgnoreCase) && AtLeast(installed, d.Version),
            "productcode" => isNew && d.Target == i.ProductCode,
            _ => d.Target == i.RegistryKey && AtLeast(isNew ? i.DisplayVersion : r.PreviousVersion, d.Version),
        };
    }

    private static bool AtLeast(string have, string want) =>
        System.Version.TryParse(have, out var h) && System.Version.TryParse(want, out var w) && h >= w;
}
