using System.Globalization;
using System.Text.RegularExpressions;
using SafeRepro.Clinic;

namespace SafeRepro;

/// <summary>How much of a value is kept. Keeps is empty for a plain placeholder. NeedsPrivacy: a part of the patient's own data stays.</summary>
public sealed record Level(string Keeps, bool NeedsPrivacy, IReadOnlyList<string> Values);

/// <summary>Values that change together: one patient field, a value that stands in several places, or all times of the message.</summary>
public sealed record Group(string Name, IReadOnlyList<Place> Places, IReadOnlyList<Level> Levels);

public readonly record struct Place(int Segment, int Field, int Repeat, int Component, int Sub);

/// <summary>
/// Splits a message into what stays and what is replaced. The list names what stays, so a field nobody thought of is replaced.
/// </summary>
public sealed partial class StandIn
{
    private static readonly HashSet<string> Stays =
    [
        "MSH-1", "MSH-2", "MSH-3", "MSH-4", "MSH-5", "MSH-6", "MSH-8", "MSH-9", "MSH-11", "MSH-12",
        "PID-0", "PID-1", "PID-8", "ORC-0", "ORC-1", "OBR-0", "OBR-1", "OBR-4", "OBR-24", "OBR-25",
        "OBX-0", "OBX-1", "OBX-2", "OBX-3", "OBX-6", "OBX-7", "OBX-8", "OBX-11", "NTE-0", "NTE-1", "NTE-2",
    ];

    private static readonly Dictionary<string, string> Names = new()
    {
        ["MSH-7"] = "Message time", ["MSH-10"] = "Message number", ["PID-2"] = "Patient number", ["PID-3"] = "Chart number", ["PID-4"] = "Other number",
        ["PID-5.1"] = "Family name", ["PID-5.2"] = "Given name", ["PID-5.3"] = "Middle name", ["PID-6"] = "Mother's name", ["PID-7"] = "Birth date",
        ["PID-9"] = "Other name", ["PID-11.1"] = "Street", ["PID-11.3"] = "City", ["PID-11.4"] = "State", ["PID-11.5"] = "Zip code",
        ["PID-11"] = "Address", ["PID-13"] = "Phone", ["PID-14"] = "Work phone", ["PID-18"] = "Account number", ["PID-19"] = "Social security number",
        ["OBR-2"] = "Order number", ["OBR-3"] = "Lab number", ["OBR-7"] = "Collection time", ["OBR-16"] = "Ordering physician", ["OBX-5"] = "Result text",
        ["NTE-3"] = "Note",
    };

    // More than one, because a patient can have the date of the placeholder.
    private static readonly string[] Wednesdays = ["20230517", "20220518", "20210519"];
    private static readonly string[] BirthDates = ["19800101", "19810101", "19820101"];

    /// <summary>The Wednesday on which the stand-in was collected.</summary>
    private readonly DateTime day;
    private readonly string birthDate;

    private readonly string[][] original;
    private readonly List<Group> groups = [];
    private readonly HashSet<string> secrets = new(StringComparer.OrdinalIgnoreCase);

    public IReadOnlyList<Group> Groups => groups;

    public StandIn(Hl7 message)
    {
        original = message.Segments.Select(s => s.ToArray()).ToArray();
        var replaced = Parts().Where(p => !IsKept(p.Place, p.Value)).ToList();
        Remember(replaced.Select(p => p.Value));
        day = Date(Wednesdays.FirstOrDefault(d => !secrets.Contains(d)) ?? Wednesdays[0])!.Value;
        birthDate = BirthDates.FirstOrDefault(d => !secrets.Contains(d)) ?? BirthDates[0];

        var times = replaced.Where(p => Id(p.Place) != "PID-7" && Date(p.Value) is not null).ToList();
        var main = times.FirstOrDefault(p => Id(p.Place) == "OBR-7");
        var collected = Date((main.Value is null ? times.FirstOrDefault() : main).Value ?? "") ?? day;
        foreach (var same in replaced.Except(times).GroupBy(p => (p.Value, Birth: Id(p.Place) == "PID-7" && Date(p.Value) is not null)))
        {
            var places = same.Select(p => p.Place).ToList();
            groups.Add(new(string.Join(", ", places.Select(Name).Distinct()), places,
                same.Key.Birth ? Births(same.Key.Value, collected, places.Count) : Texts(same.Key.Value, places.Count)));
        }
        if (times.Count > 0)
        {
            // Before the birth date, because an age is counted on the day of collection.
            groups.Insert(0, new("Times", times.Select(p => p.Place).ToList(), Times(times.Select(p => p.Value).ToList(), collected)));
        }
    }

    /// <summary>The message with each group at its level.</summary>
    public Hl7 Build(IReadOnlyList<int> levels)
    {
        // Each field is taken apart once, however many values it holds.
        var values = new Dictionary<Place, string>();
        for (var g = 0; g < groups.Count; g++)
        {
            for (var i = 0; i < groups[g].Places.Count; i++)
            {
                values[groups[g].Places[i]] = groups[g].Levels[levels[g]].Values[i];
            }
        }
        var copy = original.Select(s => s.ToArray()).ToArray();
        foreach (var (s, f) in values.Keys.Select(p => (p.Segment, p.Field)).Distinct())
        {
            copy[s][f] = string.Join('~', copy[s][f].Split('~').Select((repeat, r) =>
                string.Join('^', repeat.Split('^').Select((component, c) =>
                    string.Join('&', component.Split('&').Select((sub, u) => values.GetValueOrDefault(new(s, f, r, c, u), sub)))))));
        }
        return Hl7.Parse(string.Join("\n", copy.Select(s => s[0] == "MSH" ? "MSH|" + string.Join('|', s[2..]) : string.Join('|', s))));
    }

    /// <summary>The lines of a message built here, cut where a replaced value begins or ends.</summary>
    public static IReadOnlyList<IReadOnlyList<(string Text, bool Marked)>> Cut(Hl7 message, IReadOnlySet<Place> marked)
    {
        var lines = new List<IReadOnlyList<(string, bool)>>();
        for (var s = 0; s < message.Segments.Count; s++)
        {
            var line = new List<(string Text, bool Marked)>();
            void Put(string text, bool mark)
            {
                if (line.Count > 0 && line[^1].Marked == mark && !mark)
                {
                    line[^1] = (line[^1].Text + text, false);
                }
                else if (text != "")
                {
                    line.Add((text, mark));
                }
            }
            var fields = message.Segments[s];
            Put(fields[0], false);
            for (var f = 1; f < fields.Length; f++)
            {
                if (fields[0] == "MSH" && f <= 2)
                {
                    Put(f == 1 ? "|" : fields[2], false);
                    continue;
                }
                Put("|", false);
                var repeats = fields[f].Split('~');
                for (var r = 0; r < repeats.Length; r++)
                {
                    Put(r > 0 ? "~" : "", false);
                    var components = repeats[r].Split('^');
                    for (var c = 0; c < components.Length; c++)
                    {
                        Put(c > 0 ? "^" : "", false);
                        var subs = components[c].Split('&');
                        for (var u = 0; u < subs.Length; u++)
                        {
                            Put(u > 0 ? "&" : "", false);
                            Put(subs[u], marked.Contains(new(s, f, r, c, u)));
                        }
                    }
                }
            }
            lines.Add(line);
        }
        return lines;
    }

    /// <summary>Words and numbers of the patient that stand in this text.</summary>
    public IReadOnlyList<string> Found(string text)
    {
        var words = Words().Matches(text).Select(m => m.Value).ToHashSet(StringComparer.OrdinalIgnoreCase);
        var numbers = SplitNumbers().Matches(text).Select(m => Digits(m.Value)).ToList();
        return secrets.Where(s => words.Contains(s) || !Words().Match(s).Value.Equals(s, StringComparison.Ordinal) && text.Contains(s, StringComparison.OrdinalIgnoreCase)
                || numbers.Count > 0 && Digits(s) is { Length: >= 6 } digits && !s.Any(char.IsLetter) && numbers.Any(n => n.Contains(digits, StringComparison.Ordinal) || n == MonthFirst(s)))
            .Order(StringComparer.OrdinalIgnoreCase).ToList();
    }

    private static string Digits(string text) => string.Concat(text.Where(char.IsAsciiDigit));

    /// <summary>A date as it is written in the United States, 05/17/2023, without its signs. Empty for anything else.</summary>
    private static string MonthFirst(string secret) => secret.Length == 10 && secret[4] == '-' && secret[7] == '-' ? secret[5..7] + secret[8..] + secret[..4] : "";

    public int SecretCount => secrets.Count;

    private void Remember(IEnumerable<string> values)
    {
        foreach (var v in values)
        {
            if (v.Length >= 4)
            {
                secrets.Add(v);
            }
            foreach (Match w in Words().Matches(v))
            {
                if (w.Value.Length >= (w.Value.All(char.IsAsciiDigit) ? 4 : 3))
                {
                    secrets.Add(w.Value);
                }
            }
            if (Date(v) is { } d)
            {
                secrets.Add(v[..8]);
                secrets.Add(d.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture));
            }
        }
    }

    private IEnumerable<(Place Place, string Value)> Parts()
    {
        for (var s = 0; s < original.Length; s++)
        {
            for (var f = 1; f < original[s].Length; f++)
            {
                if (original[s][0] == "MSH" && f <= 2)
                {
                    continue;
                }
                var repeats = original[s][f].Split('~');
                for (var r = 0; r < repeats.Length; r++)
                {
                    var components = repeats[r].Split('^');
                    for (var c = 0; c < components.Length; c++)
                    {
                        var subs = components[c].Split('&');
                        for (var u = 0; u < subs.Length; u++)
                        {
                            if (subs[u].Trim() != "")
                            {
                                yield return (new(s, f, r, c, u), subs[u]);
                            }
                        }
                    }
                }
            }
        }
    }

    private string Id(Place p) => $"{original[p.Segment][0]}-{p.Field}";

    private bool IsKept(Place p, string value) => Id(p) switch
    {
        // A result stays when it is a number. Anything else in that field is text somebody typed.
        "OBX-5" => Number().IsMatch(value),
        "PID-3" => p.Component > 0 && Code().IsMatch(value),
        "PID-5" => p.Component > 5 && Code().IsMatch(value),
        var id => Stays.Contains(id),
    };

    private string Name(Place p)
    {
        var id = Id(p);
        return Names.GetValueOrDefault($"{id}.{p.Component + 1}") ?? Names.GetValueOrDefault(id) ?? $"{id}.{p.Component + 1}";
    }

    public static DateTime? Date(string value) =>
        Stamp().IsMatch(value) && DateTime.TryParseExact(value.Length >= 12 ? value[..12] : value[..8], value.Length >= 12 ? "yyyyMMddHHmm" : "yyyyMMdd",
            CultureInfo.InvariantCulture, DateTimeStyles.None, out var d) ? d : null;

    private static Level Same(string keeps, bool privacy, string value, int count) => new(keeps, privacy, Enumerable.Repeat(value, count).ToList());

    private List<Level> Texts(string value, int count)
    {
        var digits = value.All(char.IsAsciiDigit);
        var levels = new List<Level> { Same("", false, digits ? "1" : secrets.Contains("TEST") ? "SAMPLE" : "TEST", count) };
        void Add(string keeps, Func<char, char, char> map)
        {
            var n = 0;
            var text = string.Concat(value.Select(c => map(c, (char)('A' + n++ % 26))));
            if (digits && text == value)
            {
                text = text.Replace('1', '2');
            }
            if (text != levels[^1].Values[0] && !text.Equals(value, StringComparison.OrdinalIgnoreCase))
            {
                levels.Add(Same(keeps, false, text, count));
            }
        }
        Add($"{value.Length} characters", (_, letter) => digits ? '1' : letter);
        var signs = string.Join(" ", value.Where(c => !char.IsLetterOrDigit(c)).Distinct().Select(c => c == ' ' ? "space" : c.ToString()));
        Add($"{value.Length} characters, with " + (signs == "" ? "digits and letters in the same places" : $"the signs {signs} in the same places"),
            (c, letter) => char.IsDigit(c) ? '1' : char.IsLetter(c) ? letter : c);
        Add($"{value.Length} characters, with accents and small letters in the same places",
            (c, letter) => char.IsDigit(c) ? '1' : !char.IsLetter(c) ? c : !char.IsAscii(c) ? (c == 'é' ? 'ö' : 'é') : char.IsLower(c) ? char.ToLowerInvariant(letter) : letter);
        return levels;
    }

    private List<Level> Births(string value, DateTime collected, int count)
    {
        var born = Date(value)!.Value.Date;
        var on = collected.Date;
        var age = on.Year - born.Year;
        age -= born.AddYears(age) > on ? 1 : 0;
        var levels = new List<Level> { Same("", false, birthDate, count) };
        void Add(string keeps, bool privacy, DateTime d)
        {
            var text = d.ToString("yyyyMMdd", CultureInfo.InvariantCulture);
            if (d != born && text != levels[^1].Values[0])
            {
                levels.Add(Same(keeps, privacy, text, count));
            }
        }
        if (age is >= 0 and <= 89)
        {
            Add($"age {age} on the day of collection", false, day.AddYears(-age).AddDays(-183));
            var since = (on - born.AddYears(age)).Days;
            Add(since == 0 ? $"collected on the day of turning {age}" : $"age {age}, collected {since} days after the birthday", false, day.AddYears(-age).AddDays(-since));
        }
        else if (age is > 89 and < 130)
        {
            Add("older than 89", false, day.AddYears(-90).AddDays(-183));
        }
        var leap = born is { Month: 2, Day: 29 };
        if (born.Year > 1800)
        {
            Add(leap ? "born on 29 February" : $"born on {born.ToString("d MMMM", CultureInfo.InvariantCulture)}", true,
                leap ? new DateTime(DateTime.IsLeapYear(born.Year - 4) ? born.Year - 4 : born.Year - 8, 2, 29) : born.AddYears(-1));
        }
        return levels;
    }

    /// <summary>
    /// All times move by the same number of days, so the hours between them stay as they were.
    /// Safe harbor lets only the year of a date go out, so an hour or a weekday needs a signature like a day or a month.
    /// </summary>
    private List<Level> Times(List<string> values, DateTime collected)
    {
        var levels = new List<Level>
        {
            new("", false, values.Select(v => Written(v, day.AddHours(12))).ToList()),
        };
        void Add(string keeps, bool privacy, DateTime target)
        {
            if (target != collected.Date)
            {
                var days = (target - collected.Date).Days;
                levels.Add(new(keeps, privacy, values.Select(v => Written(v, Shift(Date(v)!.Value, days))).ToList()));
            }
        }
        Add($"the time of day, {collected:HH:mm}, and the hours between the times", true, day);
        Add($"the time of day, {collected:HH:mm}, on a {collected.DayOfWeek}", true, day.AddDays((int)collected.DayOfWeek - (int)day.DayOfWeek));
        if (collected.Year > 1800)
        {
            var nth = (collected.Day - 1) / 7;
            // A leap year stays a leap year, else a bug about 29 February could fall asleep.
            var year = DateTime.IsLeapYear(collected.Year) ? collected.Year == 2024 ? 2020 : 2024 : collected.Year == 2023 ? 2022 : 2023;
            var first = new DateTime(year, collected.Month, 1);
            var target = first.AddDays(((int)collected.DayOfWeek - (int)first.DayOfWeek + 7) % 7 + nth * 7);
            target = target.Month == first.Month ? target : target.AddDays(-7);
            string[] order = ["first", "second", "third", "fourth", "fifth"];
            Add($"{collected:HH:mm} on the {order[nth]} {collected.DayOfWeek} of {collected.ToString("MMMM", CultureInfo.InvariantCulture)}", true, target);
        }
        return levels;
    }

    private DateTime Shift(DateTime d, int days)
    {
        try
        {
            return d.AddDays(days);
        }
        catch (ArgumentOutOfRangeException)
        {
            return day;
        }
    }

    private static string Written(string old, DateTime d)
    {
        var text = d.ToString("yyyyMMddHHmm", CultureInfo.InvariantCulture);
        return old.Length <= 8 ? text[..8] : old.Length <= 12 ? text : text + "00" + (old.IndexOfAny(['+', '-']) is > 0 and var zone ? old[zone..] : "");
    }

    [GeneratedRegex(@"^\d{8}(\d{4}(\d{2})?(\.\d+)?([+-]\d{4})?)?$")]
    private static partial Regex Stamp();

    [GeneratedRegex(@"^[<>]?=?-?\d{1,6}(\.\d{1,6})?$")]
    private static partial Regex Number();

    [GeneratedRegex("^[A-Z]{1,8}$")]
    private static partial Regex Code();

    /// <summary>A number with signs between its digits, such as 419-555-0168.</summary>
    [GeneratedRegex(@"\d+(?:[-+. ()/]+\d+)+")]
    private static partial Regex SplitNumbers();

    [GeneratedRegex(@"[\p{L}\p{M}]+|\d+")]
    private static partial Regex Words();
}
