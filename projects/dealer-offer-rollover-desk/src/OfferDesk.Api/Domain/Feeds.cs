using System.Globalization;
using System.Text;

namespace OfferDesk.Domain;

public sealed record LineError(int Line, string Message);

static class Csv
{
    public static List<string> Split(string line)
    {
        var cells = new List<string>();
        var cell = new StringBuilder();
        var quoted = false;
        for (var i = 0; i < line.Length; i++)
        {
            var c = line[i];
            if (c == '"' && quoted && i + 1 < line.Length && line[i + 1] == '"') { cell.Append('"'); i++; }
            else if (c == '"') quoted = !quoted;
            else if (c == ',' && !quoted) { cells.Add(cell.ToString().Trim()); cell.Clear(); }
            else cell.Append(c);
        }
        cells.Add(cell.ToString().Trim());
        return cells;
    }

    public static IEnumerable<(int Line, List<string> Cells)> Rows(string text)
    {
        var n = 0;
        foreach (var raw in text.Split('\n'))
        {
            n++;
            var line = raw.Trim().TrimStart('\uFEFF');
            if (line == "" || line[0] == '#' || line.All(c => c is ',' or ' ')) continue;
            yield return (n, Split(line));
        }
    }

    public static bool Number(string s, out decimal value) =>
        decimal.TryParse(s.Replace("$", "").Replace("%", ""), NumberStyles.AllowDecimalPoint | NumberStyles.AllowThousands, CultureInfo.InvariantCulture, out value);

    public static List<string> List(string s) =>
        [.. s.Split('/', StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries).Distinct(StringComparer.OrdinalIgnoreCase)];
}

public static class BulletinFile
{
    public const int MaxPrograms = 40;
    // Each excluded pair can double the search, so the number of programs taking part in one is limited.
    public const int MaxExclusive = 16;
    const string Columns = "program,kind,value,term,residual,models,years,trims,regions,starts,ends,condition,not with";
    static readonly string[] Settings = ["floor", "standard apr", "finance term", "lease term"];

    static readonly Dictionary<string, ProgramKind> Kinds = new(StringComparer.OrdinalIgnoreCase)
    {
        ["customer cash"] = ProgramKind.CustomerCash, ["finance cash"] = ProgramKind.FinanceCash, ["lease cash"] = ProgramKind.LeaseCash,
        ["special apr"] = ProgramKind.SpecialApr, ["lease rate"] = ProgramKind.LeaseRate,
    };

    public static (Bulletin? Bulletin, IReadOnlyList<LineError> Errors) Parse(string text)
    {
        var errors = new List<LineError>();
        var settings = new Dictionary<string, decimal>();
        var programs = new List<(int Line, Incentive Program)>();
        var inTable = false;
        foreach (var (line, cells) in Csv.Rows(text))
        {
            if (inTable) { ReadProgram(line, cells, programs, errors); continue; }
            var key = cells[0].ToLowerInvariant();
            if (key == "program")
            {
                inTable = true;
                if (!string.Join(",", cells).Equals(Columns, StringComparison.OrdinalIgnoreCase)) errors.Add(new(line, $"The column names must be: {Columns}."));
            }
            else if (!Settings.Contains(key)) errors.Add(new(line, $"\"{Short(cells[0])}\" is not a setting. Expected {string.Join(", ", Settings)} or the program table."));
            else if (cells.Count < 2 || !Csv.Number(cells[1], out var value) || !SettingOk(key, value)) errors.Add(new(line, $"{key} needs a sensible number."));
            else if (settings.ContainsKey(key)) errors.Add(new(line, $"{key} is listed twice."));
            else settings[key] = value;
            if (errors.Count >= 20) break;
        }
        foreach (var missing in Settings.Where(s => !settings.ContainsKey(s) && !errors.Any(e => e.Message.StartsWith(s))))
            errors.Add(new(1, $"The line \"{missing}\" is missing."));
        if (!inTable) errors.Add(new(1, "There is no program table. It starts with the line of column names."));
        else if (programs.Count == 0 && errors.Count == 0) errors.Add(new(1, "The program table is empty."));
        if (programs.Count > MaxPrograms) errors.Add(new(programs[MaxPrograms].Line, $"At most {MaxPrograms} programs fit in one bulletin here."));

        // Rows that failed for another reason still count as known, or one mistake would be reported twice.
        var ids = Csv.Rows(text).Select(r => r.Cells[0]).ToHashSet(StringComparer.OrdinalIgnoreCase);
        foreach (var (line, p) in programs)
            foreach (var other in p.NotWith.Where(o => !ids.Contains(o)))
                errors.Add(new(line, $"{p.Id} excludes {Short(other)}, which is not in this bulletin."));
        var exclusive = programs.Where(a => programs.Any(x => x.Program != a.Program && x.Program.ConflictsWith(a.Program))).ToList();
        if (exclusive.Count > MaxExclusive) errors.Add(new(exclusive[MaxExclusive].Line, $"At most {MaxExclusive} programs may exclude each other here."));
        if (errors.Count > 0) return (null, errors.OrderBy(e => e.Line).Take(20).ToList());
        return (new(settings["floor"], settings["standard apr"], (int)settings["finance term"], (int)settings["lease term"], programs.Select(p => p.Program).ToList()), []);
    }

    static bool SettingOk(string key, decimal value) => key switch
    {
        "floor" => value is >= 0 and <= 100,
        "standard apr" => value is >= 0 and <= 40,
        _ => value is >= 6 and <= 96 && value == decimal.Truncate(value),
    };

    static void ReadProgram(int line, List<string> c, List<(int, Incentive)> programs, List<LineError> errors)
    {
        void Fail(string message) => errors.Add(new(line, message));
        if (c.Count != 13) { Fail($"Expected 13 columns, found {c.Count}."); return; }
        var id = c[0];
        if (id == "" || id.Length > 20) { Fail("The program number is empty or longer than 20 characters."); return; }
        if (programs.Any(p => p.Item2.Id.Equals(id, StringComparison.OrdinalIgnoreCase))) { Fail($"Program {id} is listed twice."); return; }
        if (!Kinds.TryGetValue(c[1], out var kind)) { Fail($"\"{Short(c[1])}\" is not a program kind. Use {string.Join(", ", Kinds.Keys)}."); return; }
        if (!Csv.Number(c[2], out var value)) { Fail($"The value \"{Short(c[2])}\" is not a number of zero or more."); return; }
        var top = kind switch { ProgramKind.SpecialApr => 40m, ProgramKind.LeaseRate => 0.02m, _ => 100_000m };
        if (value > top) { Fail($"The value {value} is too high for {c[1]}. The most is {top}."); return; }
        int term = 0;
        decimal residual = 0;
        if (kind is ProgramKind.SpecialApr or ProgramKind.LeaseRate && (!int.TryParse(c[3], NumberStyles.None, CultureInfo.InvariantCulture, out term) || term is < 6 or > 96))
        { Fail($"{c[1]} needs a term between 6 and 96 months."); return; }
        if (kind == ProgramKind.LeaseRate && (!Csv.Number(c[4], out residual) || residual is < 10 or > 95)) { Fail("lease rate needs a residual between 10 and 95 percent."); return; }
        var models = Csv.List(c[5]);
        if (models.Count == 0) { Fail("No model is named."); return; }
        var years = new List<int>();
        foreach (var y in Csv.List(c[6]))
            if (int.TryParse(y, NumberStyles.None, CultureInfo.InvariantCulture, out var year) && year is >= 1990 and <= 2100) years.Add(year); else { Fail($"\"{Short(y)}\" is not a model year."); return; }
        if (years.Count == 0) { Fail("No model year is named."); return; }
        var trims = Csv.List(c[7]);
        var regions = Csv.List(c[8]);
        if (trims.Count == 0 || regions.Count == 0) { Fail("Trims and regions need a value. Use \"all\" for no limit."); return; }
        if (!Day(c[9], out var starts) || !Day(c[10], out var ends)) { Fail("Dates look like 2026-12-31."); return; }
        if (ends < starts) { Fail($"{id} ends before it starts."); return; }
        if (c[11].Length > 60) { Fail("The condition is longer than 60 characters."); return; }
        programs.Add((line, new(id, kind, value, term, residual, models, years, trims, regions, starts, ends, c[11], Csv.List(c[12]))));
    }

    static bool Day(string s, out DateOnly day) => DateOnly.TryParseExact(s, "yyyy-MM-dd", CultureInfo.InvariantCulture, DateTimeStyles.None, out day);
    internal static string Short(string s) => s.Length > 40 ? s[..40] + "..." : s;
}

public static class InventoryFile
{
    public const int MaxRows = 500;
    const string Columns = "stock,vin,year,model,trim,msrp,price";

    /// <summary>An empty or zero price is kept: it becomes a hold on that vehicle, not a refusal of the whole file.</summary>
    public static (IReadOnlyList<Vehicle> Vehicles, IReadOnlyList<LineError> Errors) Parse(string dealerId, string text)
    {
        var errors = new List<LineError>();
        var cars = new List<Vehicle>();
        var stocks = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var header = false;
        foreach (var (line, c) in Csv.Rows(text))
        {
            if (!header)
            {
                header = true;
                if (string.Join(",", c).Equals(Columns, StringComparison.OrdinalIgnoreCase)) continue;
                return ([], [new(line, $"The first line must be: {Columns}.")]);
            }
            if (c.Count != 7) errors.Add(new(line, $"Expected 7 columns, found {c.Count}."));
            else if (c[0] is "" or { Length: > 20 }) errors.Add(new(line, "The stock number is empty or longer than 20 characters."));
            else if (!stocks.Add(c[0])) errors.Add(new(line, $"Stock number {c[0]} is listed twice."));
            else if (c[1].Length > 20) errors.Add(new(line, "The VIN is longer than 20 characters."));
            else if (!int.TryParse(c[2], NumberStyles.None, CultureInfo.InvariantCulture, out var year) || year is < 1990 or > 2100) errors.Add(new(line, $"\"{BulletinFile.Short(c[2])}\" is not a model year."));
            else if (c[3] == "" || c[3].Length > 40 || c[4].Length > 40) errors.Add(new(line, "The model is empty, or the model or trim is longer than 40 characters."));
            else if (!Money(c[5], out var msrp) || !Money(c[6], out var price)) errors.Add(new(line, "MSRP and price must be amounts up to 1,000,000, or empty."));
            else cars.Add(new(dealerId, c[0], c[1].ToUpperInvariant(), year, c[3], c[4], msrp, price));
            if (errors.Count >= 20) break;
            if (cars.Count > MaxRows) { errors.Add(new(line, $"At most {MaxRows} vehicles per dealer here.")); break; }
        }
        if (errors.Count == 0 && cars.Count == 0) errors.Add(new(1, "There are no vehicles in this feed."));
        return errors.Count > 0 ? ([], errors) : (cars, []);
    }

    static bool Money(string s, out decimal value)
    {
        value = 0;
        return s == "" || (Csv.Number(s, out value) && value <= 1_000_000 && decimal.Round(value, 2) == value);
    }
}
