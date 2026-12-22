namespace Packager;

public record Detection(string Kind, string Target, string Version);

public record Package
{
    public string App { get; init; } = "";
    public string Version { get; init; } = "";
    public string Engine { get; init; } = "";
    public string InstallArgs { get; init; } = "";
    public string? CloseProcess { get; init; }
    public Detection Detection { get; init; } = new("registry", "", "");

    public string InstallCommand => Engine == "MSI"
        ? $"msiexec /i \"{Slug}-{Version}.msi\" {InstallArgs}".TrimEnd()
        : $"\"{Slug}-{Version}-setup.exe\" {InstallArgs}".TrimEnd();

    public string Slug => App.ToLowerInvariant().Replace(' ', '-');

    public string DetectionScript() => Detection.Kind switch
    {
        "file" => $"$f = Get-Item \"{Detection.Target}\" -ErrorAction SilentlyContinue\nif ($f -and [version]$f.VersionInfo.FileVersion -ge [version]'{Detection.Version}') {{ 'Detected'; exit 0 }}\nexit 1",
        "productcode" => $"if (Get-ItemProperty \"HKLM:\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{Detection.Target}\" -ErrorAction SilentlyContinue) {{ 'Detected'; exit 0 }}\nexit 1",
        _ => $"$k = Get-ItemProperty \"HKLM:\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{Detection.Target}\" -ErrorAction SilentlyContinue\nif ($k -and [version]$k.DisplayVersion -ge [version]'{Detection.Version}') {{ 'Detected'; exit 0 }}\nexit 1",
    };
}

public class CatalogEntry
{
    public int Id { get; set; }
    public string App { get; set; } = "";
    public string Vendor { get; set; } = "";
    public string Category { get; set; } = "";
    public string Engine { get; set; } = "";
    public string InstallArgs { get; set; } = "";
    public string DetectionKind { get; set; } = "registry";
    public string Notes { get; set; } = "";
    public string Text => $"{App} {Vendor} {Category} {Engine} installer {Notes}";
}

public class Lesson
{
    public int Id { get; set; }
    public string Key { get; set; } = "";
    public string Text { get; set; } = "";
    public string? DetectionKind { get; set; }
    public string? CloseProcess { get; set; }
    public string? InstallArgs { get; set; }
}

/// <summary>What the simulated installer really does. The agent never reads this; only the sandbox does.</summary>
public record Installer(
    string SilentArgs, string RegistryKey, string DisplayVersion, string FilePath, string ProductCode,
    string? LockedBy = null, bool ForcesReboot = false);

public record Release(
    string Id, string App, string Vendor, string Version, string PreviousVersion, string Html, Installer Installer);
