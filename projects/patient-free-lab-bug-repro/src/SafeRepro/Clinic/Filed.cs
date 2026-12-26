using System.Globalization;

namespace SafeRepro.Clinic;

public sealed record ResultRow(string Test, string Value, string Unit, string Flag);

public sealed record Filed(string Label, DateTime CollectedUtc, int Age, IReadOnlyList<ResultRow> Rows);

public sealed record Range(decimal Low, decimal High);

/// <summary>Invented ranges, only good enough for a demo.</summary>
public static class Ranges
{
    /// <summary>Null when the test has no range of its own by age. Then the range the lab sent counts.</summary>
    public static Range? For(string code, bool adult) => code switch
    {
        "6768-6" => adult ? new(40, 130) : new(70, 390),
        "2160-0" => adult ? new(0.6m, 1.3m) : new(0.3m, 1.0m),
        _ => null,
    };

    public static Range? Read(string text)
    {
        var at = text.Split('-');
        return at.Length == 2 && decimal.TryParse(at[0], CultureInfo.InvariantCulture, out var low)
            && decimal.TryParse(at[1], CultureInfo.InvariantCulture, out var high) ? new(low, high) : null;
    }
}
