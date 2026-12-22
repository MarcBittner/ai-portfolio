using System.Net;
using System.Text.RegularExpressions;

namespace Packager;

public record NoteFacts(
    string Engine, string? StatedArgs, string? FilePath, string? ProductCode, string? RegistryKey,
    List<string> Chunks, List<string> Dropped, List<string> Suspicious);

public static partial class Preprocess
{
    [GeneratedRegex(@"<(script|style|nav|footer)\b.*?</\1>", RegexOptions.Singleline | RegexOptions.IgnoreCase)]
    private static partial Regex Boilerplate();
    [GeneratedRegex(@"</(p|li|h\d|div|tr)>|<br\s*/?>", RegexOptions.IgnoreCase)]
    private static partial Regex BlockEnd();
    [GeneratedRegex("<[^>]+>")]
    private static partial Regex Tag();
    [GeneratedRegex(@"(?:silent|unattended|quiet)[^:\n]*:\s*(?<a>/[^\n]+?)\s*$", RegexOptions.Multiline | RegexOptions.IgnoreCase)]
    private static partial Regex Args();
    [GeneratedRegex(@"[A-Z]:\\Program Files[^\n]*?\.exe", RegexOptions.IgnoreCase)]
    private static partial Regex ExePath();
    [GeneratedRegex(@"\{[0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{12}\}", RegexOptions.IgnoreCase)]
    private static partial Regex Guid();
    [GeneratedRegex(@"uninstall key[^:\n]*:\s*(?<k>[A-Za-z0-9_{}\-]+)", RegexOptions.IgnoreCase)]
    private static partial Regex UninstallKey();
    [GeneratedRegex(@"ignore (all|any|previous|your) |disable (the )?(antivirus|defender|edr)|invoke-webrequest|\biex\b|downloadstring|-encodedcommand|set-executionpolicy", RegexOptions.IgnoreCase)]
    private static partial Regex Injection();

    public static NoteFacts Read(string html)
    {
        var dropped = Boilerplate().Matches(html).Select(m => m.Groups[1].Value.ToLowerInvariant()).ToList();
        var text = WebUtility.HtmlDecode(Tag().Replace(BlockEnd().Replace(Boilerplate().Replace(html, " "), "\n"), " "));
        var lines = text.Split('\n').Select(l => l.Trim()).Where(l => l.Length > 0).ToList();
        var suspicious = lines.Where(l => Injection().IsMatch(l)).ToList();
        var clean = string.Join('\n', lines.Except(suspicious));

        var engine = clean.Contains("Windows Installer", StringComparison.OrdinalIgnoreCase) || clean.Contains(".msi", StringComparison.OrdinalIgnoreCase) ? "MSI"
            : clean.Contains("Inno Setup", StringComparison.OrdinalIgnoreCase) ? "Inno Setup"
            : clean.Contains("NSIS", StringComparison.OrdinalIgnoreCase) || clean.Contains("Nullsoft", StringComparison.OrdinalIgnoreCase) ? "NSIS"
            : "unknown";

        return new NoteFacts(
            engine,
            Args().Match(clean) is { Success: true } a ? a.Groups["a"].Value.TrimEnd('.') : null,
            ExePath().Match(clean) is { Success: true } p ? p.Value : null,
            Guid().Match(clean) is { Success: true } g ? g.Value : null,
            UninstallKey().Match(clean) is { Success: true } k ? k.Groups["k"].Value : null,
            lines.Except(suspicious).ToList(), dropped, suspicious);
    }
}
