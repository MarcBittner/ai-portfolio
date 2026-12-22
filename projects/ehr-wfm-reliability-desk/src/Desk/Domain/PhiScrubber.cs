using System.Text.RegularExpressions;

namespace Desk.Domain;

public record Scrubbed(string Text, List<string> Removed);

public static partial class PhiScrubber
{
    [GeneratedRegex(@"\bMRN[-\s#:]*\d{4,}\b", RegexOptions.IgnoreCase)] private static partial Regex Mrn();
    [GeneratedRegex(@"\b\d{3}-\d{2}-\d{4}\b")] private static partial Regex Ssn();
    [GeneratedRegex(@"(\(\d{3}\)\s?|\b\d{3}[-.\s])\d{3}[-.\s]\d{4}\b")] private static partial Regex Phone();
    [GeneratedRegex(@"\b(0?[1-9]|1[0-2])/(0?[1-9]|[12]\d|3[01])/(19|20)\d{2}\b")] private static partial Regex Date();
    [GeneratedRegex(@"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")] private static partial Regex Email();

    public static Scrubbed Scrub(string? text, IEnumerable<string> residentNames)
    {
        var removed = new List<string>();
        var result = text ?? "";

        void Apply(Regex pattern, string label) =>
            result = pattern.Replace(result, _ => { removed.Add(label); return $"[{label}]"; });

        Apply(Mrn(), "record number");
        Apply(Ssn(), "social security number");
        Apply(Phone(), "phone");
        Apply(Date(), "date");
        Apply(Email(), "email");
        foreach (var name in residentNames)
            foreach (var part in name.Split(' ').Prepend(name))
                Apply(new Regex($@"\b{Regex.Escape(part)}\b", RegexOptions.IgnoreCase), "resident");

        return new Scrubbed(result, removed);
    }
}
