using System.Diagnostics;
using SafeRepro.Clinic;

namespace SafeRepro;

/// <summary>What the intake did with a message. Two failures are the same when Kind, Method and Line are.</summary>
public sealed record Outcome(string Kind, string Method, int Line, string Text, Filed? Filed, string WantedFlag = "", int WrongRow = 0)
{
    public bool Failed => Kind != "";

    public bool SameAs(Outcome other) => (Kind, Method, Line, WantedFlag, WrongRow) == (other.Kind, other.Method, other.Line, other.WantedFlag, other.WrongRow);

    public string Where => $"{Kind} in {Method}(), Intake.cs line {Line}";

    public static Outcome Run(Hl7 message, bool withFix = false)
    {
        Filed filed;
        try
        {
            filed = withFix ? FixedIntake.File(message) : Intake.File(message);
        }
        catch (Exception e) when (e is not BadInput)
        {
            var frame = new StackTrace(e, true).GetFrames()
                .FirstOrDefault(f => f.GetMethod()?.DeclaringType is { } t && (t == typeof(Intake) || t == typeof(FixedIntake)));
            return new Outcome(e.GetType().Name, frame?.GetMethod()?.Name ?? "File", frame?.GetFileLineNumber() ?? 0, e.Message.ReplaceLineEndings(" "), null);
        }
        // The lab sends its own flag. A different one here is a failure that throws nothing.
        var flags = message.Rows("OBX").Select(row => row("8")).ToList();
        for (var i = 0; i < flags.Count; i++)
        {
            var flag = filed.Rows[i].Flag;
            if (flags[i] is "H" or "L" or "N" && flag is "H" or "L" or "N" && flags[i] != flag)
            {
                return new Outcome("Wrong flag", "Row", Source.LineOf("var flag ="),
                    $"The lab flagged result {i + 1} {flags[i]}. The intake filed it as {flag}.", filed, flags[i], i);
            }
        }
        return new Outcome("", "", 0, "", filed);
    }
}

/// <summary>The source of the intake, as it was compiled.</summary>
public static class Source
{
    public static readonly string Broken = Read("Intake.cs");
    public static readonly string Fixed = Read("FixedIntake.cs");

    public static string Read(string name)
    {
        using var s = typeof(Source).Assembly.GetManifestResourceStream(name) ?? throw new InvalidOperationException(name);
        return new StreamReader(s).ReadToEnd().ReplaceLineEndings("\n");
    }

    public static int LineOf(string text) => Broken[..Broken.IndexOf(text, StringComparison.Ordinal)].Count(c => c == '\n') + 1;

    public static string Line(int number) => Broken.Split('\n').ElementAtOrDefault(number - 1)?.Trim() ?? "";

    /// <summary>One method with its comments, from the signature to the closing brace.</summary>
    public static string Method(string source, string name)
    {
        var lines = source.Split('\n');
        var from = Array.FindIndex(lines, l => l.StartsWith("    p", StringComparison.Ordinal) && l.Contains($" {name}(", StringComparison.Ordinal));
        if (from < 0)
        {
            return "";
        }
        var to = Array.FindIndex(lines, from, l => l == "    }" || l.EndsWith(';') && l.StartsWith("        ", StringComparison.Ordinal) && lines[from].EndsWith("=>", StringComparison.Ordinal));
        return string.Join("\n", lines[from..(to + 1)].Select(l => l.Length > 4 ? l[4..] : l));
    }
}
