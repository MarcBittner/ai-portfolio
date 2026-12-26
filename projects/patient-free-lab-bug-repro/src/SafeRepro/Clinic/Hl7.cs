namespace SafeRepro.Clinic;

/// <summary>Something the visitor can correct. The text says what.</summary>
public sealed class BadInput(string message) : Exception(message);

/// <summary>A lab message in HL7 v2: one segment per line, fields by |, components by ^.</summary>
public sealed class Hl7
{
    public const int MaxLength = 8000;
    private readonly List<string[]> segments = [];

    public IReadOnlyList<string[]> Segments => segments;

    public static Hl7 Parse(string? text)
    {
        var lines = (text ?? "").Split(['\r', '\n'], StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        if (lines.Length == 0)
        {
            throw new BadInput("Paste a lab message first.");
        }
        if (text!.Length > MaxLength)
        {
            throw new BadInput($"This message is longer than {MaxLength} characters.");
        }
        if (!lines[0].StartsWith("MSH|^~\\&|", StringComparison.Ordinal))
        {
            throw new BadInput("This is not an HL7 v2 message. The first line has to begin with MSH|^~\\&|");
        }
        var m = new Hl7();
        foreach (var line in lines)
        {
            var fields = line.Split('|');
            if (fields[0].Length != 3 || !fields[0].All(char.IsAsciiLetterOrDigit))
            {
                throw new BadInput($"Line {m.segments.Count + 1} does not begin with the name of a segment, such as PID or OBX.");
            }
            if (fields[0] == "MSH" && m.segments.Count > 0)
            {
                throw new BadInput($"Line {m.segments.Count + 1} begins a second message. Check one message at a time.");
            }
            // In MSH the first field is the separator itself, so its fields count from one place later.
            m.segments.Add(fields[0] == "MSH" ? ["MSH", "|", .. fields[1..]] : fields);
        }
        return m;
    }

    /// <summary>For example "PID-5.1": first PID, field 5, component 1. Empty when it is not there.</summary>
    public string this[string path] => Read(segments.FirstOrDefault(s => s[0] == path[..3]), path[4..]);

    public IEnumerable<Func<string, string>> Rows(string name) =>
        segments.Where(s => s[0] == name).Select(s => (Func<string, string>)(place => Read(s, place)));

    private static string Read(string[]? segment, string place)
    {
        var at = place.Split('.');
        var field = segment?.ElementAtOrDefault(int.Parse(at[0])) ?? "";
        return field.Split('~')[0].Split('^').ElementAtOrDefault(at.Length > 1 ? int.Parse(at[1]) - 1 : 0) ?? "";
    }

    public override string ToString() => string.Join("\n", segments.Select(s => s[0] == "MSH" ? "MSH|" + string.Join('|', s[2..]) : string.Join('|', s)));
}
