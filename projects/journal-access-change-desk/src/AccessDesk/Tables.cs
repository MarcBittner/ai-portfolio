using System.Globalization;
using System.Text;

namespace AccessDesk;

public record Tables(string Customers, string Titles, string Collections, string Agreements, string AccessRows, string Ranges, string Log, int GraceDays, PackageRule PackageRule);

/// <summary>Reads and writes the seven tables as CSV. The sample goes through the same reader as a visitor's own data.</summary>
public static class TableFile
{
    static readonly Dictionary<string, (string Label, string[] Columns, int Max)> Shapes = new()
    {
        ["customers"] = ("Libraries", ["id", "name", "networks"], 60),
        ["titles"] = ("Titles", ["id", "name"], 120),
        ["collections"] = ("Collections", ["collection", "title", "from", "to"], 300),
        ["agreements"] = ("Agreements", ["id", "customer", "product", "start", "end", "issues from", "keeps paid years", "signed"], 300),
        ["access-rows"] = ("Access rows", ["id", "agreement", "customer", "product", "start", "end", "issues from", "keeps paid years", "extra until"], 300),
        ["ranges"] = ("Address ranges", ["id", "customer", "range"], 300),
        ["log"] = ("Reading log", ["date", "address", "network", "title", "issued", "free", "answer", "reads"], 3000),
    };
    const int MaxPerCustomer = 40;

    public static Tables Sample()
    {
        static string File(string name)
        {
            using var reader = new StreamReader(typeof(TableFile).Assembly.GetManifestResourceStream(name) ?? throw new InvalidOperationException($"Sample {name} is missing"));
            return reader.ReadToEnd();
        }
        return new(File("customers"), File("titles"), File("collections"), File("agreements"), File("access-rows"), File("ranges"), File("log"), 31, PackageRule.Today);
    }

    sealed class Line(string table, int number, Dictionary<string, string> cells, List<string> errors)
    {
        string At => $"{table}, line {number}";
        public void Fail(string text) => errors.Add($"{At}: {text}");
        public string Optional(string column) => cells[column];
        public string Text(string column)
        {
            if (cells[column] == "") Fail($"{column} is empty.");
            else if (cells[column].Length > 120) Fail($"{column} is longer than 120 characters.");
            return cells[column];
        }
        public DateOnly Day(string column)
        {
            if (DateOnly.TryParseExact(cells[column], "yyyy-MM-dd", CultureInfo.InvariantCulture, DateTimeStyles.None, out var day) && day.Year is >= 1600 and <= 2200) return day;
            Fail($"{column} \"{Net.Short(cells[column])}\" is not a date like 2026-02-05.");
            return default;
        }
        public DateOnly? MaybeDay(string column) => cells[column] == "" ? null : Day(column);
        public bool Either(string column, string yes, string no)
        {
            var text = cells[column].ToLowerInvariant();
            if (text != yes && text != no) Fail($"{column} has to be {yes} or {no}.");
            return text == yes;
        }
        public string Known(string column, HashSet<string> known, string what)
        {
            var text = Text(column);
            if (text != "" && !known.Contains(text)) Fail($"{what} \"{Net.Short(text)}\" is not in the list.");
            return text;
        }
        public void Try(Action action) { try { action(); } catch (Refused e) { foreach (var x in e.Errors) Fail(x); } }
    }

    static List<T> Rows<T>(string key, string? text, List<string> errors, Func<Line, T> make)
    {
        var (label, columns, max) = Shapes[key];
        var lines = (text ?? "").Split('\n').Select((l, i) => (Text: l.TrimEnd('\r').TrimStart('\uFEFF'), Number: i + 1)).Where(l => l.Text.Trim() != "").ToList();
        if (lines.Count == 0) { errors.Add($"{label} is empty. The first line names the columns: {string.Join(",", columns)}"); return []; }
        var separator = lines[0].Text.Contains('\t') ? '\t' : ',';
        var head = Cells(lines[0].Text, separator).Select(h => h.ToLowerInvariant()).ToList();
        var missing = columns.Where(c => !head.Contains(c)).ToList();
        if (missing.Count > 0) { errors.Add($"{label}: the first line has no column {string.Join(", ", missing)}. It needs {string.Join(",", columns)}"); return []; }
        if (lines.Count - 1 > max) { errors.Add($"{label} has {lines.Count - 1:N0} lines. The limit is {max:N0}."); return []; }
        var rows = new List<T>();
        foreach (var (line, number) in lines.Skip(1))
        {
            var cells = Cells(line, separator);
            if (cells.Count != head.Count) { errors.Add($"{label}, line {number}: {Say.Count(cells.Count, "cell")}, but {Say.Count(head.Count, "column")}."); continue; }
            rows.Add(make(new(label, number, columns.ToDictionary(c => c, c => cells[head.IndexOf(c)]), errors)));
        }
        return rows;
    }

    static List<string> Cells(string line, char separator)
    {
        var cells = new List<string>();
        var cell = new StringBuilder();
        var quoted = false;
        for (var i = 0; i < line.Length; i++)
        {
            var c = line[i];
            if (quoted && c == '"' && i + 1 < line.Length && line[i + 1] == '"') { cell.Append('"'); i++; }
            else if (c == '"') quoted = !quoted;
            else if (c == separator && !quoted) { cells.Add(cell.ToString().Trim()); cell.Clear(); }
            else cell.Append(c);
        }
        cells.Add(cell.ToString().Trim());
        return cells;
    }

    public static (Contracts Contracts, Site Site, List<Read> Log) Read(Tables t)
    {
        var errors = new List<string>();
        HashSet<string> Ids(string label, IEnumerable<string> ids)
        {
            var seen = new HashSet<string>();
            foreach (var id in ids) if (!seen.Add(id)) errors.Add($"{label}: the id \"{Net.Short(id)}\" is used twice.");
            return seen;
        }
        void NotTooMany(string label, IEnumerable<string> customers)
        {
            foreach (var g in customers.GroupBy(c => c).Where(g => g.Count() > MaxPerCustomer)) errors.Add($"{label}: {Net.Short(g.Key)} has {g.Count()} lines. The limit for one library is {MaxPerCustomer}.");
        }

        var customers = Rows("customers", t.Customers, errors, l => new Customer(l.Text("id"), l.Text("name"), [.. l.Optional("networks").Split(';', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)]));
        var customerIds = Ids("Libraries", customers.Select(c => c.Id));
        var titles = Rows("titles", t.Titles, errors, l => new Title(l.Text("id"), l.Text("name")));
        var titleIds = Ids("Titles", titles.Select(x => x.Id));
        var packages = Rows("collections", t.Collections, errors, l =>
        {
            var m = new Membership(l.Text("collection"), l.Known("title", titleIds, "Title"), l.Day("from"), l.MaybeDay("to"));
            if (m.To < m.From) l.Fail("the title leaves before it joins.");
            if (titleIds.Contains(m.Package)) l.Fail("a collection cannot have the same name as a title.");
            return m;
        });
        HashSet<string> products = [.. titleIds, .. packages.Select(p => p.Package)];
        var agreements = Rows("agreements", t.Agreements, errors, l =>
        {
            var a = new Agreement(l.Text("id"), l.Known("customer", customerIds, "Library"), l.Known("product", products, "Collection or title"), l.Day("start"), l.Day("end"), l.Day("issues from"), l.Either("keeps paid years", "yes", "no"), l.Either("signed", "yes", "no"));
            if (a.End < a.Start) l.Fail("it ends before it starts.");
            return a;
        });
        Ids("Agreements", agreements.Select(a => a.Id));
        NotTooMany("Agreements", agreements.Select(a => a.Customer));
        var rows = Rows("access-rows", t.AccessRows, errors, l =>
        {
            var r = new AccessRow(l.Text("id"), l.Optional("agreement"), l.Known("customer", customerIds, "Library"), l.Known("product", products, "Collection or title"), l.Day("start"), l.Day("end"), l.Day("issues from"), l.Either("keeps paid years", "yes", "no"), l.MaybeDay("extra until"));
            if (r.End < r.Start) l.Fail("it ends before it starts.");
            return r;
        });
        Ids("Access rows", rows.Select(r => r.Id));
        NotTooMany("Access rows", rows.Select(r => r.Customer));
        var ranges = Rows("ranges", t.Ranges, errors, l =>
        {
            var r = new AddressRange(l.Text("id"), l.Known("customer", customerIds, "Library"), l.Text("range"));
            l.Try(() => r = r with { Block = string.Join(", ", Net.ParseMany(r.Block)) });
            return r;
        });
        Ids("Address ranges", ranges.Select(r => r.Id));
        var log = Rows("log", t.Log, errors, l =>
        {
            var count = 0;
            if (!int.TryParse(l.Optional("reads"), NumberStyles.None, CultureInfo.InvariantCulture, out count) || count is < 1 or > 1_000_000) l.Fail("reads has to be a whole number from 1 to 1,000,000.");
            var r = new Read(l.Day("date"), l.Text("address"), l.Optional("network"), l.Known("title", titleIds, "Title"), l.Day("issued"), l.Either("free", "yes", "no"), l.Either("answer", "open", "refused"), count);
            l.Try(() => Net.Address(r.Address));
            if (r.Issued > r.Date) l.Fail("the issue came out after it was read.");
            return r;
        });
        if (log.Count == 0 && errors.Count == 0) errors.Add("Reading log has no reads, so there is nothing to replay.");
        if (t.GraceDays is < 0 or > Changes.MaxGrace) errors.Add($"Grace is a number of days from 0 to {Changes.MaxGrace}.");
        if (!Enum.IsDefined(t.PackageRule)) errors.Add("Choose how paid years are judged.");
        if (errors.Count > 0) throw new Refused([.. errors.Take(12), .. errors.Count > 12 ? [$"And {errors.Count - 12} more."] : Array.Empty<string>()]);
        return (new(customers, titles, packages, agreements), new(t.GraceDays, t.PackageRule, rows, ranges, []), log);
    }

    public static Tables Write(Contracts c, Site s, List<Read> log)
    {
        static string D(DateOnly? d) => d?.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture) ?? "";
        static string Yes(bool b) => b ? "yes" : "no";
        static string Cell(string x) => x.IndexOfAny([',', '"']) >= 0 ? $"\"{x.Replace("\"", "\"\"")}\"" : x;
        static string File(string key, IEnumerable<string[]> rows) => string.Join("\n", rows.Prepend(Shapes[key].Columns).Select(r => string.Join(",", r.Select(Cell)))) + "\n";
        return new(
            File("customers", c.Customers.Select(x => new[] { x.Id, x.Name, string.Join("; ", x.Networks) })),
            File("titles", c.Titles.Select(x => new[] { x.Id, x.Name })),
            File("collections", c.Packages.Select(x => new[] { x.Package, x.Title, D(x.From), D(x.To) })),
            File("agreements", c.Agreements.Select(x => new[] { x.Id, x.Customer, x.Product, D(x.Start), D(x.End), D(x.IssuesFrom), Yes(x.KeepsPaidYears), Yes(x.Signed) })),
            File("access-rows", s.Rows.Select(x => new[] { x.Id, x.Agreement, x.Customer, x.Product, D(x.Start), D(x.End), D(x.IssuesFrom), Yes(x.KeepsPaidYears), D(x.ExtraUntil) })),
            File("ranges", s.Ranges.Select(x => new[] { x.Id, x.Customer, x.Block })),
            File("log", log.Select(x => new[] { D(x.Date), x.Address, x.Network, x.Title, D(x.Issued), Yes(x.Free), x.Open ? "open" : "refused", x.Count.ToString(CultureInfo.InvariantCulture) })),
            s.GraceDays, s.PackageRule);
    }
}
