using System.Text.RegularExpressions;

namespace Rehearsal.Api;

public record Statement(string Sql, string? Comment);

public record NamedQuery(string Name, string Sql, bool IsRead);

public record MigrationStatement(string Sql, string? Comment, int Unit, bool InTransaction, bool AfterRollout)
{
    public bool IsSetting => SqlScript.Starts(Sql, "SET");
}

public static partial class SqlScript
{
    const int MaxStatements = 60, MaxQueries = 10;

    static readonly string[] Allowed =
    [
        "ALTER TABLE", "ALTER INDEX", "ALTER SEQUENCE", "ALTER TYPE", "ALTER VIEW",
        "CREATE TABLE", "CREATE INDEX", "CREATE UNIQUE INDEX", "CREATE VIEW", "CREATE OR REPLACE VIEW",
        "CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", "CREATE TRIGGER", "CREATE OR REPLACE TRIGGER",
        "CREATE SEQUENCE", "CREATE TYPE",
        "DROP TABLE", "DROP INDEX", "DROP VIEW", "DROP TRIGGER", "DROP FUNCTION", "DROP SEQUENCE", "DROP TYPE",
        "INSERT", "UPDATE", "DELETE", "TRUNCATE", "WITH", "DO", "COMMENT",
        "SET LOCK_TIMEOUT", "SET STATEMENT_TIMEOUT",
    ];

    public static List<Statement> Tables(string script)
    {
        var parts = Split(script);
        if (parts.Count is 0 or > MaxStatements) throw new InputException($"Current tables: give 1 to {MaxStatements} statements.");
        foreach (var p in parts) RequireAllowed(p.Sql, "Current tables");
        return parts;
    }

    public static List<MigrationStatement> Migration(string script)
    {
        var result = new List<MigrationStatement>();
        bool open = false, after = false;
        var unit = 0;
        foreach (var part in Split(script))
        {
            var comment = part.Comment;
            if (comment is not null && PhaseMarker().Match(comment) is { Success: true } phase)
            {
                if (open) throw new InputException("A phase marker cannot stand inside a transaction.");
                after = phase.Groups[1].Value.Equals("after", StringComparison.OrdinalIgnoreCase);
                comment = string.Join("\n", comment.Split('\n').Where(l => !PhaseMarker().IsMatch(l))).Trim();
                if (comment.Length == 0) comment = null;
            }
            if (Starts(part.Sql, "BEGIN") || Starts(part.Sql, "START TRANSACTION"))
            {
                if (open) throw new InputException("The script opens a transaction inside another one. Add a COMMIT before it.");
                open = true;
                unit++;
                continue;
            }
            if (Starts(part.Sql, "COMMIT") || Starts(part.Sql, "END"))
            {
                if (!open) throw new InputException("The script has a COMMIT without a START TRANSACTION.");
                open = false;
                continue;
            }
            RequireAllowed(part.Sql, "Migration script");
            if (!open) unit++;
            result.Add(new(part.Sql, comment, unit, open, after));
        }
        if (open) throw new InputException("The script opens a transaction and has no COMMIT.");
        if (result.All(s => s.IsSetting)) throw new InputException("The migration script has no statement to rehearse.");
        if (result.Count > MaxStatements) throw new InputException($"The migration script has more than {MaxStatements} statements.");
        return result;
    }

    public static List<NamedQuery> Queries(string script, string which)
    {
        var result = new List<NamedQuery>();
        foreach (var part in Split(script))
        {
            var name = part.Comment?.Split('\n')[^1].Trim();
            if (string.IsNullOrEmpty(name))
                throw new InputException($"Queries of {which}: put a comment line with a name above each query, such as '-- Open a request'.");
            if (name.Length > 60) throw new InputException($"Queries of {which}: the name '{name[..30]}...' is longer than 60 characters.");
            if (result.Any(q => q.Name == name)) throw new InputException($"Queries of {which}: the name '{name}' is used twice.");
            string[] verbs = ["SELECT", "WITH", "INSERT", "UPDATE", "DELETE"];
            if (!verbs.Any(v => Starts(part.Sql, v)))
                throw new InputException($"Queries of {which}: '{name}' must be a SELECT, INSERT, UPDATE or DELETE.");
            var read = Starts(part.Sql, "SELECT") || (Starts(part.Sql, "WITH") && !WritingCte().IsMatch(part.Sql));
            result.Add(new(name, part.Sql, read));
        }
        if (result.Count is 0 or > MaxQueries) throw new InputException($"Queries of {which}: give 1 to {MaxQueries} queries.");
        return result;
    }

    public static bool Starts(string sql, string words) =>
        Regex.IsMatch(sql, "^" + string.Join(@"\s+", words.Split(' ')) + @"\b", RegexOptions.IgnoreCase);

    static void RequireAllowed(string sql, string where)
    {
        if (Allowed.Any(a => Starts(sql, a))) return;
        var words = sql.Split((char[]?)null, 3, StringSplitOptions.RemoveEmptyEntries);
        var name = string.Join(' ', words.Take(words[0].ToUpperInvariant() is "CREATE" or "ALTER" or "DROP" or "SET" ? 2 : 1));
        throw new InputException($"{where}: '{name}' statements cannot be rehearsed here.");
    }

    public static List<Statement> Split(string script)
    {
        script = script.TrimStart('\uFEFF').Replace("\r\n", "\n");
        var result = new List<Statement>();
        var comments = new List<string>();
        int start = -1, i = 0;

        void Close(int end)
        {
            if (start >= 0) result.Add(new(script[start..end].Trim(), comments.Count > 0 ? string.Join("\n", comments) : null));
            comments.Clear();
            start = -1;
        }

        while (i < script.Length)
        {
            var c = script[i];
            if (c == '-' && Next(i) == '-')
            {
                var end = script.IndexOf('\n', i);
                if (end < 0) end = script.Length;
                if (start < 0) comments.Add(script[(i + 2)..end].Trim());
                i = end;
            }
            else if (c == '/' && Next(i) == '*') i = BlockCommentEnd(script, i);
            else if (c == ';') { Close(i); i++; }
            else
            {
                if (start < 0 && !char.IsWhiteSpace(c)) start = i;
                if (c == '\'') i = QuoteEnd(script, i, '\'', IsEscapeString(script, i));
                else if (c == '"') i = QuoteEnd(script, i, '"', false);
                else if (c == '$' && !(i > 0 && IsWord(script[i - 1])) && DollarTag().Match(script, i) is { Success: true } tag)
                {
                    var end = script.IndexOf(tag.Value, i + tag.Length, StringComparison.Ordinal);
                    if (end < 0) throw new InputException($"A {tag.Value} quote is never closed.");
                    i = end + tag.Length;
                }
                else i++;
            }
        }
        Close(script.Length);
        return result;

        char Next(int at) => at + 1 < script.Length ? script[at + 1] : '\0';
    }

    /// <summary>Splits on commas that are not inside brackets or quotes: the actions of one ALTER TABLE.</summary>
    public static List<string> SplitActions(string text)
    {
        var result = new List<string>();
        int depth = 0, start = 0, i = 0;
        while (i < text.Length)
        {
            var c = text[i];
            if (c is '\'' or '"') { i = QuoteEnd(text, i, c, c == '\'' && IsEscapeString(text, i)); continue; }
            if (c == '(') depth++;
            if (c == ')') depth--;
            if (c == ',' && depth == 0) { result.Add(text[start..i].Trim()); start = i + 1; }
            i++;
        }
        result.Add(text[start..].Trim());
        return result;
    }

    static bool IsWord(char c) => char.IsLetterOrDigit(c) || c == '_';

    static bool IsEscapeString(string s, int quote) =>
        quote > 0 && s[quote - 1] is 'e' or 'E' && (quote == 1 || !IsWord(s[quote - 2]));

    static int QuoteEnd(string s, int i, char quote, bool backslash)
    {
        for (i++; i < s.Length; i++)
        {
            if (backslash && s[i] == '\\') { i++; continue; }
            if (s[i] == quote) return i + 1;
        }
        throw new InputException($"A {quote} quote is never closed.");
    }

    static int BlockCommentEnd(string s, int i)
    {
        var depth = 0;
        for (; i + 1 < s.Length; i++)
        {
            if (s[i] == '/' && s[i + 1] == '*') { depth++; i++; }
            else if (s[i] == '*' && s[i + 1] == '/')
            {
                i++;
                if (--depth == 0) return i + 1;
            }
        }
        throw new InputException("A /* comment is never closed.");
    }

    [GeneratedRegex(@"\G\$(?:[A-Za-z_]\w*)?\$")]
    private static partial Regex DollarTag();

    [GeneratedRegex(@"^\s*phase:\s*(before|after)\b", RegexOptions.IgnoreCase | RegexOptions.Multiline)]
    private static partial Regex PhaseMarker();

    [GeneratedRegex(@"\b(INSERT\s+INTO|UPDATE|DELETE\s+FROM)\b", RegexOptions.IgnoreCase)]
    private static partial Regex WritingCte();
}
