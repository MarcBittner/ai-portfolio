using FeeChange.AccountService;
using FeeChange.BranchScreen;
using FeeChange.Contracts;
using FeeChange.FeeCalculator;
using FeeChange.LedgerFile;
using FeeChange.StatementPrinter;
using Npgsql;

namespace FeeChange.Desk;

public sealed record Column(string Table, string Name, string Type)
{
    public string Id => $"{Table}.{Name}";
}

public sealed record Impact(
    SortedDictionary<string, List<string>> Touched, List<string> OtherReaders,
    List<string> ChangedColumns, List<string> AddedColumns, int AccountNumberReaders)
{
    public static IReadOnlyList<IBankProgram> Programs() =>
        [new Accounts(), new Calculator(), new LedgerWriter(), new Printer(), new Screen()];

    /// <summary>Compares the running system with the changed one and asks who reads or knows each difference.</summary>
    public static async Task<Impact> Analyze(
        NpgsqlConnection db, Release next, IReadOnlyList<IBankProgram> programs, string extra = "")
    {
        var now = Release.Current;
        var schema = (await db.Query("SELECT current_schema()", r => r.GetString(0))).Single();
        var before = await Columns(db, schema);
        var labels = await Labels(db);
        var readsNow = new Dictionary<string, HashSet<string>>();
        foreach (var p in programs) readsNow[p.Key] = await Reads(db, schema, p.Reads(now));

        await db.Run("SAVEPOINT change");
        await db.Run(next.Migration);
        var after = await Columns(db, schema);
        var newLabels = (await Labels(db)).Except(labels).ToList();
        var readsNext = new Dictionary<string, HashSet<string>>();
        foreach (var p in programs) readsNext[p.Key] = await Reads(db, schema, p.Reads(next));
        await db.Run("ROLLBACK TO SAVEPOINT change");

        // Views are asked after the comparison: one nobody listed would stop the column change itself.
        if (extra != "") await db.Run(extra);
        var views = await ViewReaders(db, schema);

        var changed = before.Values.Where(c => after.TryGetValue(c.Id, out var a) && a.Type != c.Type).ToList();
        var added = after.Keys.Where(id => !before.ContainsKey(id)).ToList();
        var newCodes = next.Reasons.Labels.Keys.Except(now.Reasons.Labels.Keys).ToList();
        var codeWidth = next.Layout.Width("reason");
        var accountWidth = next.Layout.Width("account");

        var touched = new SortedDictionary<string, List<string>>(StringComparer.Ordinal);
        foreach (var p in programs)
        {
            var why = new List<string>();
            var refs = CodeRefs.Of(p.GetType().Assembly);

            foreach (var c in changed.Where(c => readsNow[p.Key].Contains(c.Id)))
                why.Add($"reads the database column {c.Id}, which changes from {c.Type} to {after[c.Id].Type}");
            foreach (var id in added.Where(readsNext[p.Key].Contains))
                why.Add($"starts reading the new database column {id}");
            if (newLabels.Count > 0 && readsNow[p.Key].Contains("fee_reason.label"))
                why.Add($"prints its words from the table fee_reason, which gets a new row: {string.Join(", ", newLabels)}");

            if (refs.Contains(nameof(LedgerLayout)))
            {
                foreach (var code in newCodes.Where(code => code.Length > codeWidth))
                    why.Add($"the ledger file has a fixed column of {codeWidth} characters for the fee reason; the new code {code} has {code.Length} and does not fit");
                if (next.Numbers.Digits > accountWidth)
                    why.Add($"the ledger file has a fixed column of {accountWidth} characters for the account number; {next.Numbers.Digits} digits do not fit");
                if (next.Layout.Length != now.Layout.Length)
                    why.Add($"the ledger line grows from {now.Layout.Length} to {next.Layout.Length} characters");
            }
            if (refs.Contains(nameof(LoaderSpec)) && (!next.Loader.Codes.SequenceEqual(now.Loader.Codes)
                    || !next.Loader.LineLengths.SequenceEqual(now.Loader.LineLengths)))
                why.Add("its loader at the general ledger has to learn the new form before the file changes");
            if (refs.Contains(nameof(FeeRule)) && next.Rule != now.Rule)
                why.Add("holds the waiver rule that changes");
            if (refs.Contains(nameof(ReasonCodes)) && newCodes.Count > 0)
                why.Add($"its code uses the list of fee reasons, which gets {string.Join(", ", newCodes)}");
            if (refs.Contains(nameof(AccountNumber)) && next.Numbers != now.Numbers)
                why.Add($"its code checks account numbers: {now.Numbers.Digits} digits today, {next.Numbers.Digits} after");
            if (refs.Contains(nameof(ApprovalRule)) && next.Approval != now.Approval)
                why.Add("audit point A-14: it approves fee changes, and must now require a second person");

            if (why.Count > 0) touched[p.Key] = why;
        }

        var altered = changed.Select(c => c.Id).ToHashSet();
        var others = views.Where(v => v.Column is var id && altered.Contains(id))
            .Select(v => $"database view {v.View} reads {v.Column}").ToList();
        var numberReaders = programs.Count(p => readsNow[p.Key].Any(id => id.EndsWith(".account_no"))
            || CodeRefs.Of(p.GetType().Assembly).Contains(nameof(AccountNumber)));
        return new(touched, others, [.. changed.Select(c => c.Id)], added, numberReaders);
    }

    private static async Task<Dictionary<string, Column>> Columns(NpgsqlConnection db, string schema) =>
        (await db.Query("""
            SELECT table_name, column_name,
                   data_type || COALESCE('(' || character_maximum_length || ')', '')
            FROM information_schema.columns WHERE table_schema = $1
            """, r => new Column(r.GetString(0), r.GetString(1), System.Text.RegularExpressions.Regex.Replace(r.GetString(2), @"^character varying\((\d+)\)$", "$1 characters")), schema))
        .ToDictionary(c => c.Id);

    private static async Task<List<string>> Labels(NpgsqlConnection db) =>
        await db.Query("SELECT code FROM fee_reason", r => r.GetString(0));

    private const string DependsOn = """
        SELECT DISTINCT v.relname, t.relname, a.attname
        FROM pg_rewrite w
        JOIN pg_class v ON v.oid = w.ev_class
        JOIN pg_namespace n ON n.oid = v.relnamespace AND n.nspname = $1
        JOIN pg_depend d ON d.classid = 'pg_rewrite'::regclass AND d.objid = w.oid
             AND d.refclassid = 'pg_class'::regclass AND d.refobjsubid > 0 AND d.refobjid <> v.oid
        JOIN pg_class t ON t.oid = d.refobjid
        JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = d.refobjsubid
        """;

    // PostgreSQL itself says which columns a statement reads: make it a view and ask the catalog.
    private static async Task<HashSet<string>> Reads(NpgsqlConnection db, string schema, IReadOnlyList<string> queries)
    {
        var columns = new HashSet<string>();
        foreach (var query in queries)
        {
            await db.Run("SAVEPOINT probe");
            await db.Run($"CREATE VIEW read_probe AS {query}");
            foreach (var id in await db.Query($"{DependsOn} WHERE v.relname = 'read_probe'",
                         r => $"{r.GetString(1)}.{r.GetString(2)}", schema))
                columns.Add(id);
            await db.Run("ROLLBACK TO SAVEPOINT probe");
        }
        return columns;
    }

    // The account service's own view is part of that program; any other view is a reader nobody may have listed.
    private static async Task<List<(string View, string Column)>> ViewReaders(NpgsqlConnection db, string schema) =>
        await db.Query($"{DependsOn} WHERE v.relname <> 'account_fee_v'",
            r => (r.GetString(0), $"{r.GetString(1)}.{r.GetString(2)}"), schema);
}
