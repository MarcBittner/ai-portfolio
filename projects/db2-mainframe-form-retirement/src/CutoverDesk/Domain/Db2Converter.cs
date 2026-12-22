using System.Text.RegularExpressions;

namespace CutoverDesk.Domain;

public sealed record Conversion(string Sql, List<string> Changes, List<string> NeedsPerson);

public static partial class Db2Converter
{
    /// <summary>One function argument with balanced parentheses.</summary>
    static string Argument(string name) => $@"(?<{name}>(?>[^()]+|\((?<{name}_open>)|\)(?<-{name}_open>))*(?({name}_open)(?!)))";

    static readonly (string Pattern, string Replacement, string Note)[] Rules =
    [
        (@"\bCURRENT[ _]TIMESTAMP\b", "SYSDATETIME()", "CURRENT TIMESTAMP became SYSDATETIME()"),
        (@"\bCURRENT[ _]DATE\b", "CAST(SYSDATETIME() AS date)", "CURRENT DATE became CAST(SYSDATETIME() AS date)"),
        (@"\bVALUE\s*\(", "COALESCE(", "VALUE() became COALESCE()"),
        (@"\bDAYS\s*\(" + Argument("a") + @"\)\s*-\s*DAYS\s*\(" + Argument("b") + @"\)", "DATEDIFF(day, ${b}, ${a})", "DAYS(a) - DAYS(b) became DATEDIFF(day, b, a)"),
        (@"\bSUBSTR\s*\(([^(),]+),([^(),]+),([^(),]+)\)", "SUBSTRING($1,$2,$3)", "SUBSTR() became SUBSTRING()"),
        (@"\|\|", "+", "|| became +, which also returns NULL when either side is NULL"),
    ];

    static readonly (string Pattern, string Note)[] Unsupported =
    [
        (@"\bDAYS\s*\(", "DAYS() on its own has no direct equivalent"),
        (@"\bSUBSTR\s*\(", "SUBSTR() with two or nested arguments: choose the length"),
        (@"\bOPTIMIZE\s+FOR\b", "OPTIMIZE FOR is a DB2 access path hint: retest the plan on SQL Server"),
        (@"\bLISTAGG\s*\(", "LISTAGG must be rewritten as STRING_AGG"),
        (@"\bDIGITS\s*\(", "DIGITS() has no equivalent: pad with RIGHT() to the DB2 column width"),
    ];

    public static Conversion Convert(string db2)
    {
        var literals = new List<string>();
        var sql = Literal().Replace(db2.Trim().TrimEnd(';'), m => { literals.Add(m.Value); return $"\u00a7{literals.Count - 1}\u00a7"; });
        var changes = new List<string>();
        var person = new List<string>();

        foreach (var (pattern, replacement, note) in Rules)
        {
            if (!Regex.IsMatch(sql, pattern, RegexOptions.IgnoreCase)) continue;
            sql = Regex.Replace(sql, pattern, replacement, RegexOptions.IgnoreCase);
            changes.Add(note);
        }

        if (Isolation().IsMatch(sql))
        {
            sql = Isolation().Replace(sql, "");
            changes.Add("WITH UR removed");
            person.Add("WITH UR allowed uncommitted reads: decide on snapshot isolation before cutover");
        }

        var fetch = Fetch().Match(sql);
        if (fetch.Success)
        {
            var rows = fetch.Groups[1].Success ? fetch.Groups[1].Value : "1";
            if (Select().Matches(sql).Count == 1)
            {
                sql = Fetch().Replace(sql, "");
                sql = Select().Replace(sql, m => $"{m.Value} TOP ({rows})", 1);
                changes.Add($"FETCH FIRST {rows} ROWS ONLY became TOP ({rows})");
            }
            else person.Add("FETCH FIRST in a statement with more than one SELECT: place TOP by hand");
        }

        person.AddRange(Unsupported.Where(u => Regex.IsMatch(sql, u.Pattern, RegexOptions.IgnoreCase)).Select(u => u.Note));
        sql = Placeholder().Replace(sql, m => literals[int.Parse(m.Groups[1].Value)]);
        return new Conversion(sql.TrimEnd() + ";", changes, person);
    }

    /// <summary>Carries over server and database only. Credentials are never copied.</summary>
    public static Conversion ConnectionString(string db2)
    {
        var parts = db2.Split(';', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
            .Select(p => p.Split('=', 2)).Where(p => p.Length == 2)
            .ToDictionary(p => p[0].Trim(), p => p[1].Trim(), StringComparer.OrdinalIgnoreCase);
        var person = new List<string>();
        var server = parts.GetValueOrDefault("Server")?.Split(':')[0] ?? parts.GetValueOrDefault("Hostname");
        if (server is null) person.Add("No server or host name found");
        if (!parts.TryGetValue("Database", out var database)) person.Add("No database name found");
        var changes = new List<string> { "Port 1433 replaces the DB2 port", "Encrypt=True turned on" };
        if (parts.ContainsKey("UID") || parts.ContainsKey("PWD"))
            changes.Add("User name and password dropped: the application pool account signs in");
        return new Conversion(person.Count > 0 ? "" :
            $"Server=tcp:{server!.Replace("db2", "sql", StringComparison.OrdinalIgnoreCase)},1433;Database={database};Integrated Security=True;Encrypt=True;",
            changes, person);
    }

    [GeneratedRegex(@"'(?:[^']|'')*'")] private static partial Regex Literal();
    [GeneratedRegex(@"\s+WITH\s+UR\b", RegexOptions.IgnoreCase)] private static partial Regex Isolation();
    [GeneratedRegex(@"\s+FETCH\s+FIRST\s+(?:(\d+)\s+)?ROWS?\s+ONLY\b", RegexOptions.IgnoreCase)] private static partial Regex Fetch();
    [GeneratedRegex(@"\bSELECT(\s+DISTINCT)?\b", RegexOptions.IgnoreCase)] private static partial Regex Select();
    [GeneratedRegex("\u00a7(\\d+)\u00a7")] private static partial Regex Placeholder();
}
