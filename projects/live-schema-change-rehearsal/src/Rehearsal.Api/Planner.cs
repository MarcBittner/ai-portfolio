using System.Globalization;
using System.Text;
using System.Text.RegularExpressions;
using Npgsql;

namespace Rehearsal.Api;

/// <summary>
/// Rewrites a migration into two phases: steps that both versions can live with, then the clean-up for when the old
/// version is gone. It knows a fixed list of patterns and says so when a statement needs a person.
/// </summary>
public class Planner(ScratchServer server)
{
    public async Task<Plan> Build(Release release, Options options, CancellationToken ct)
    {
        options.Validate();
        var tables = SqlScript.Tables(release.Tables);
        var script = SqlScript.Migration(release.Migration);
        return await Rehearser.InScratch(server, async (db, token) =>
        {
            var c = await db.Guest(token);
            await Rehearser.Apply(c, tables, token);
            var writer = new PlanWriter(c, options, script, release.OldVersion, token);
            return await writer.Write();
        }, ct);
    }
}

sealed partial class PlanWriter(NpgsqlConnection c, Options options, List<MigrationStatement> script, string oldVersion, CancellationToken ct)
{
    const string Name = """(?:"(?:[^"]|"")+"|[A-Za-z_][\w$]*)""";
    const RegexOptions Loose = RegexOptions.IgnoreCase | RegexOptions.Singleline;

    enum Kind { Lock, Free, Transaction }
    record Line(string Sql, string Why, Kind Kind);
    record Column(string Type, bool NotNull, string? Default);

    readonly List<Line> before = [], after = [];
    readonly List<string> notes = [];
    readonly Dictionary<string, long> rehearsalRows = [];
    readonly HashSet<string> filled = [];

    int Batch => (int)Math.Clamp(options.WriteRowsPerSecond * options.MaxBlockSeconds / 10, 100, 5000);

    public async Task<Plan> Write()
    {
        for (var i = 0; i < script.Count; i++)
        {
            var s = script[i];
            if (s.IsSetting) continue;
            if (s.AfterRollout) Late(s.Sql, s.Comment ?? "Already planned for after the rollout.");
            else await Rewrite(s, script.Skip(i + 1).ToList());

            // The real statement moves the catalog on, so the next one is planned against what it will find.
            try { await c.Run(Regex.Replace(s.Sql, @"\bCONCURRENTLY\b", "", RegexOptions.IgnoreCase), ct); }
            catch (PostgresException e)
            {
                notes.Add($"This statement fails and needs a person: {Short(s.Sql)} PostgreSQL says: {e.MessageText}.");
            }
        }
        return new(Render(), notes);
    }

    async Task Rewrite(MigrationStatement s, List<MigrationStatement> later)
    {
        var sql = s.Sql;
        if (Regex.Match(sql, $@"^ALTER\s+TABLE\s+(?:IF\s+EXISTS\s+)?(?:ONLY\s+)?(?:public\.)?({Name})\s+(.+)$", Loose) is { Success: true } alter)
        {
            foreach (var action in SqlScript.SplitActions(alter.Groups[2].Value))
                await Alter(alter.Groups[1].Value, action, later);
        }
        else if (Regex.Match(sql, $@"^CREATE\s+(UNIQUE\s+)?INDEX\s+(?!CONCURRENTLY)(.+?\bON\s+(?:ONLY\s+)?(?:public\.)?({Name}).*)$", Loose) is { Success: true } index
                 && await Exists(index.Groups[3].Value))
        {
            var t = index.Groups[3].Value;
            if (await Quick(t)) Now(sql, $"{Bare(t)} is small, so a plain index is quick enough.");
            else Free($"CREATE {(index.Groups[1].Success ? "UNIQUE " : "")}INDEX CONCURRENTLY {index.Groups[2].Value}", "Builds the index while people keep writing. It cannot run inside a transaction.");
        }
        else if (Regex.Match(sql, $@"^UPDATE\s+(?:public\.)?({Name})\s+SET\s+(.+?)(?:\s+WHERE\s+(.+))?$", Loose) is { Success: true } update)
            await Update(sql, update.Groups[1].Value, update.Groups[2].Value, update.Groups[3].Success ? update.Groups[3].Value : null, later);
        else if (SqlScript.Starts(sql, "DROP INDEX") && !Regex.IsMatch(sql, @"\bCONCURRENTLY\b", RegexOptions.IgnoreCase))
        {
            after.Add(new(Regex.Replace(sql, @"^DROP\s+INDEX", "DROP INDEX CONCURRENTLY", RegexOptions.IgnoreCase),
                $"{oldVersion} may still need this index to be fast.", Kind.Free));
        }
        else if (SqlScript.Starts(sql, "DROP TABLE") || SqlScript.Starts(sql, "DROP VIEW") || SqlScript.Starts(sql, "TRUNCATE"))
            Late(sql, $"{oldVersion} may still read it.");
        else if (Regex.IsMatch(sql, @"^(CREATE|DROP)\s+(UNIQUE\s+)?INDEX\s+CONCURRENTLY", RegexOptions.IgnoreCase)
                 || (SqlScript.Starts(sql, "DO") && Regex.IsMatch(sql, @"\bCOMMIT\b", RegexOptions.IgnoreCase)))
        {
            foreach (Match copy in Regex.Matches(sql, $@"\bUPDATE\s+(?:public\.)?({Name})\s+SET\s+({Name})\s*=\s*({Name})\s+(?:WHERE|;)", Loose))
                await KeepInStep(copy.Groups[1].Value, copy.Groups[3].Value, copy.Groups[2].Value);
            Free(sql, s.Comment ?? "Unchanged. It already commits as it goes.");
        }
        else Now(sql, s.Comment ?? "Unchanged.");
    }

    async Task Alter(string t, string action, List<MigrationStatement> later)
    {
        var whole = $"ALTER TABLE {t} {action}";
        Match m;
        if (!await Exists(t)) Now(whole, "Unchanged.");
        else if ((m = Regex.Match(action, $@"^RENAME\s+TO\s+({Name})$", Loose)).Success)
        {
            var name = m.Groups[1].Value;
            before.Add(new($"BEGIN;\n{whole};\nCREATE VIEW {t} AS SELECT * FROM {name};\nCOMMIT", $"{oldVersion} keeps using the old name through a view.", Kind.Transaction));
            Late($"DROP VIEW {t}", "The old name is no longer used.");
        }
        else if ((m = Regex.Match(action, $@"^RENAME\s+(?:COLUMN\s+)?({Name})\s+TO\s+({Name})$", Loose)).Success)
            await RenameColumn(t, m.Groups[1].Value, m.Groups[2].Value, whole);
        else if ((m = Regex.Match(action, $@"^ALTER\s+(?:COLUMN\s+)?({Name})\s+SET\s+NOT\s+NULL$", Loose)).Success)
            await NotNull(t, m.Groups[1].Value, whole);
        else if ((m = Regex.Match(action, $@"^ADD\s+(?:CONSTRAINT\s+({Name})\s+)?((?:FOREIGN\s+KEY|CHECK)\b.*)$", Loose)).Success && !Regex.IsMatch(action, @"NOT\s+VALID\s*$", RegexOptions.IgnoreCase))
        {
            var name = m.Groups[1].Success ? m.Groups[1].Value : Sql.Quote($"{(action.Contains("FOREIGN", StringComparison.OrdinalIgnoreCase) ? "FK" : "CK")}_{Bare(t)}_{before.Count + 1}");
            if (await Quick(t)) { Now(whole, $"{Bare(t)} is small, so checking its rows is quick."); return; }
            Now($"ALTER TABLE {t} ADD CONSTRAINT {name} {m.Groups[2].Value} NOT VALID", "New rows are checked from now on. Old rows are not read yet, so the lock is short.");
            Now($"ALTER TABLE {t} VALIDATE CONSTRAINT {name}", "Reads the old rows under a lock that lets people read and write.");
        }
        else if ((m = Regex.Match(action, $@"^ADD\s+CONSTRAINT\s+({Name})\s+UNIQUE\s*(\(.*\))$", Loose)).Success && !await Quick(t))
        {
            Free($"CREATE UNIQUE INDEX CONCURRENTLY {m.Groups[1].Value} ON {t} {m.Groups[2].Value}", "Builds the unique index while people keep writing.");
            Now($"ALTER TABLE {t} ADD CONSTRAINT {m.Groups[1].Value} UNIQUE USING INDEX {m.Groups[1].Value}", "Turns the finished index into the constraint. No rows are read.");
        }
        else if ((m = Regex.Match(action, $@"^DROP\s+(?!CONSTRAINT)(?:COLUMN\s+)?(?:IF\s+EXISTS\s+)?({Name})(?:\s+(?:CASCADE|RESTRICT))?$", Loose)).Success)
        {
            if (await Describe(t, m.Groups[1].Value) is { NotNull: true, Default: null })
                Now($"ALTER TABLE {t} ALTER COLUMN {m.Groups[1].Value} DROP NOT NULL", "The new version no longer fills this column.");
            Late(whole, $"{oldVersion} still reads this column.");
        }
        else if (Regex.IsMatch(action, $@"^ADD\s+(?!CONSTRAINT|PRIMARY|UNIQUE|FOREIGN|CHECK|EXCLUDE)", Loose) && await Rewrites(whole))
            await AddComputedColumn(t, action, whole);
        else if (Regex.IsMatch(action, $@"^ALTER\s+(?:COLUMN\s+)?{Name}\s+(?:SET\s+DATA\s+)?TYPE\b", Loose) && await Rewrites(whole))
        {
            Now(whole, "NOT SOLVED: rewrites the whole table under an exclusive lock.");
            notes.Add($"Needs a person: {Short(whole)} rewrites the table. Add a second column with the new type and a new name, copy it like a rename, and let the new version use that name.");
        }
        else Now(whole, "Unchanged. Changes the catalog only.");
    }

    async Task RenameColumn(string t, string from, string to, string whole)
    {
        var column = await Describe(t, from);
        if (column is null) { Now(whole, "Unchanged."); return; }
        var constraints = await c.List($"""
            SELECT conname::text FROM pg_constraint WHERE conrelid = {Oid(t)} AND contype IN ('p', 'u', 'f', 'c', 'x')
            AND (SELECT attnum FROM pg_attribute WHERE attrelid = {Oid(t)} AND attname = {Sql.Text(Bare(from))}) = ANY (conkey)
            """, r => r.GetString(0), ct);
        if (constraints.Count > 0)
        {
            Now(whole, $"NOT SOLVED: {oldVersion} breaks here.");
            notes.Add($"Needs a person: {Short(whole)} The constraint {string.Join(", ", constraints)} covers the column, and a copied column would need its own.");
            return;
        }
        Now($"ALTER TABLE {t} ADD COLUMN {to} {column.Type}", $"Expand: the new column stands next to the old one, so {oldVersion} keeps working.");
        await KeepInStep(t, from, to, dropLater: false);
        await Backfill(t, $"{to} = {from}", $"{to} IS DISTINCT FROM {from}", "Copies the rows that existed before the trigger.", $"UPDATE {t} SET {to} = {from}");
        await CopyIndexes(t, from, to);
        if (column.NotNull) Proof(t, to);
        if (column.Default is not null) Late($"ALTER TABLE {t} ALTER COLUMN {to} SET DEFAULT {column.Default}", "The default moves to the new column.");
        DropSync(t, SyncName(t, to));
        Late($"ALTER TABLE {t} DROP COLUMN {from}", "The old column is no longer used.");
        after.Add(new($"DROP FUNCTION {SyncName(t, to)}()", "The trigger function is no longer used.", Kind.Lock));
    }

    /// <summary>Two columns, two app versions: whichever column a version writes, the trigger copies to the other.</summary>
    async Task KeepInStep(string t, string from, string to, bool dropLater = true)
    {
        if (dropLater && (await Describe(t, from) is null || await Describe(t, to) is null)) return;
        var name = SyncName(t, to);
        Now($"""
            CREATE FUNCTION {name}() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
              IF TG_OP = 'INSERT' THEN
                IF NEW.{to} IS NOT NULL THEN NEW.{from} := NEW.{to}; ELSE NEW.{to} := NEW.{from}; END IF;
              ELSIF NEW.{to} IS DISTINCT FROM OLD.{to} THEN NEW.{from} := NEW.{to};
              ELSE NEW.{to} := NEW.{from};
              END IF;
              RETURN NEW;
            END $$
            """, "Copies a write to either column into the other one.");
        Now($"CREATE TRIGGER {name} BEFORE INSERT OR UPDATE ON {t} FOR EACH ROW EXECUTE FUNCTION {name}()",
            "From here, a write by one version is seen by the other.");
        if (!dropLater) return;
        DropSync(t, name);
        after.Add(new($"DROP FUNCTION {name}()", "The trigger function is no longer used.", Kind.Lock));
    }

    async Task Update(string sql, string t, string set, string? where, List<MigrationStatement> later)
    {
        if (!await Exists(t) || await Quick(t)) { Now(sql, "Few rows, so one statement is quick enough."); return; }
        if (Regex.IsMatch(set, @"\b(FROM|RETURNING)\b", Loose) || Regex.IsMatch(where ?? "", @"\bRETURNING\b", Loose))
        {
            Now(sql, "NOT SOLVED: changes many rows in one transaction.");
            notes.Add($"Needs a person: {Short(sql)} It joins or returns rows, so it cannot be cut into batches safely.");
            return;
        }
        if (Regex.Match(set, $@"^({Name})\s*=\s*({Name})$", Loose) is { Success: true } copy && await Describe(t, copy.Groups[2].Value) is not null)
        {
            await KeepInStep(t, copy.Groups[2].Value, copy.Groups[1].Value);
            where = (where is null ? "" : $"({where}) AND ") + $"{copy.Groups[1].Value} IS DISTINCT FROM {copy.Groups[2].Value}";
        }
        // "SET x = 'value' WHERE x IS NULL" followed by NOT NULL: the old version goes on writing NULL.
        if (Regex.Match(set, $@"^({Name})\s*=\s*('(?:[^']|'')*'|-?[\d.]+|true|false)$", Loose) is { Success: true } fill
            && where is not null && Regex.IsMatch(where, $@"^{Regex.Escape(fill.Groups[1].Value)}\s+IS\s+NULL$", Loose)
            && later.Any(l => Regex.IsMatch(l.Sql, $@"{Regex.Escape(fill.Groups[1].Value)}\s+SET\s+NOT\s+NULL", Loose)))
        {
            var (column, value) = (fill.Groups[1].Value, fill.Groups[2].Value);
            var name = Ident("fill", t, column);
            Now($"""
                CREATE FUNCTION {name}() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN
                  IF NEW.{column} IS NULL THEN NEW.{column} := {value}; END IF;
                  RETURN NEW;
                END $$
                """, $"{oldVersion} still writes NULL here. A default does not help, because it sends NULL itself.");
            Now($"CREATE TRIGGER {name} BEFORE INSERT OR UPDATE ON {t} FOR EACH ROW EXECUTE FUNCTION {name}()", $"Fills the value for {oldVersion}, so the column can become required.");
            Late($"DROP TRIGGER {name} ON {t}", $"Contract: from here {oldVersion} cannot come back, because its empty values are refused.");
            after.Add(new($"DROP FUNCTION {name}()", "The trigger function is no longer used.", Kind.Lock));
            filled.Add(Bare(t) + "." + Bare(column));
        }
        await Backfill(t, set, where, "Small batches, each with its own commit, so no row is locked for long.", sql);
    }

    async Task Backfill(string t, string set, string? where, string why, string fallback)
    {
        if (await Quick(t))
        {
            Now(where is null ? $"UPDATE {t} SET {set}" : $"UPDATE {t} SET {set} WHERE {where}", $"{Bare(t)} is small, so one statement is quick enough.");
            return;
        }
        var key = await c.List($"""
            SELECT a.attname::text FROM pg_index i JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = i.indkey[0]
            WHERE i.indrelid = {Oid(t)} AND i.indisprimary AND i.indnkeyatts = 1 AND a.atttypid IN ('int2'::regtype, 'int4'::regtype, 'int8'::regtype)
            """, r => r.GetString(0), ct);
        if (key.Count == 0)
        {
            Now(fallback, "NOT SOLVED: changes many rows in one transaction.");
            notes.Add($"Needs a person: {Short(fallback)} {Bare(t)} has no single integer key to cut batches by.");
            return;
        }
        var id = Sql.Quote(key[0]);
        if (Regex.IsMatch(key[0], "^[a-z_][a-z0-9_]*$")) id = key[0];
        Free($"""
            DO $$
            DECLARE
              lo bigint;
              hi bigint;
            BEGIN
              SELECT min({id}), max({id}) INTO lo, hi FROM {t};
              WHILE lo <= hi LOOP
                UPDATE {t} SET {set}
                WHERE {id} >= lo AND {id} < lo + {Batch}{(where is null ? "" : $" AND ({where})")};
                COMMIT;
                lo := lo + {Batch};
              END LOOP;
            END $$
            """, why);
    }

    async Task NotNull(string t, string column, string whole)
    {
        if (await Quick(t) || await Describe(t, column) is { NotNull: true }) { Now(whole, "Quick on this table."); return; }
        if (filled.Contains(Bare(t) + "." + Bare(column))) { Proof(t, column); return; }
        Proof(t, column, late: true);
        notes.Add($"{Bare(column)} becomes required only after {oldVersion} is gone, because the script does not say what to store when {oldVersion} leaves it empty.");
    }

    /// <summary>A validated CHECK lets SET NOT NULL skip its own read of the table.</summary>
    void Proof(string t, string column, bool late = false)
    {
        var name = Ident("ck", t, column + "_filled");
        Action<string, string> add = late ? Late : Now;
        add($"ALTER TABLE {t} ADD CONSTRAINT {name} CHECK ({column} IS NOT NULL) NOT VALID", "Checks new rows only, so the lock is short.");
        add($"ALTER TABLE {t} VALIDATE CONSTRAINT {name}", "Reads the old rows under a lock that lets people read and write.");
        add($"ALTER TABLE {t} ALTER COLUMN {column} SET NOT NULL", "PostgreSQL trusts the checked constraint and does not read the table again.");
        add($"ALTER TABLE {t} DROP CONSTRAINT {name}", "Its work is done.");
    }

    async Task CopyIndexes(string t, string from, string to)
    {
        var indexes = await c.List($"""
            SELECT c.relname::text, pg_get_indexdef(i.indexrelid) FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid
            WHERE i.indrelid = {Oid(t)} AND NOT i.indisprimary
            AND (SELECT attnum FROM pg_attribute WHERE attrelid = i.indrelid AND attname = {Sql.Text(Bare(from))}) = ANY (i.indkey::int2[])
            """, r => (Name: r.GetString(0), Definition: r.GetString(1)), ct);
        foreach (var (name, definition) in indexes)
        {
            var body = definition[definition.IndexOf(" USING ", StringComparison.Ordinal)..];
            var word = Regex.Escape(Regex.IsMatch(Bare(from), "^[a-z_][a-z0-9_]*$") ? Bare(from) : Sql.Quote(Bare(from)));
            body = Regex.Replace(body, $@"(?<![\w""]){word}(?![\w""])", to.Replace("$", "$$"));
            var copy = name.Contains(Bare(from)) ? name.Replace(Bare(from), Bare(to)) : name + "_" + Bare(to);
            Free($"CREATE {(definition.StartsWith("CREATE UNIQUE") ? "UNIQUE " : "")}INDEX CONCURRENTLY {Sql.Quote(copy)} ON {t}{body}",
                $"The new column needs its own copy of {name}, or the new version reads the whole table.");
        }
    }

    async Task AddComputedColumn(string t, string action, string whole)
    {
        var m = Regex.Match(action, $@"^ADD\s+(?:COLUMN\s+)?({Name})\s+(.+?)\s+(?:NOT\s+NULL\s+)?DEFAULT\s+(.+?)(\s+NOT\s+NULL)?$", Loose);
        if (!m.Success)
        {
            Now(whole, "NOT SOLVED: rewrites the whole table under an exclusive lock.");
            notes.Add($"Needs a person: {Short(whole)} rewrites the table.");
            return;
        }
        var (column, type, value) = (m.Groups[1].Value, m.Groups[2].Value, m.Groups[3].Value);
        Now($"ALTER TABLE {t} ADD COLUMN {column} {type}", "Adds the column empty. The computed default would rewrite the whole table here.");
        Now($"ALTER TABLE {t} ALTER COLUMN {column} SET DEFAULT {value}", "New rows get their value from now on.");
        await Backfill(t, $"{column} = {value}", $"{column} IS NULL", "Fills the old rows in small batches.", $"UPDATE {t} SET {column} = {value}");
        if (Regex.IsMatch(action, @"\bNOT\s+NULL\b", RegexOptions.IgnoreCase)) Proof(t, column);
    }

    // ---- What the catalog says ----

    static string Oid(string t) => $"to_regclass({Sql.Text("public." + t)})::oid";

    Task<bool> Exists(string t) => c.Scalar<bool>($"SELECT to_regclass({Sql.Text("public." + t)}) IS NOT NULL", ct);

    async Task<Column?> Describe(string t, string column) => (await c.List($"""
        SELECT format_type(a.atttypid, a.atttypmod), a.attnotnull, pg_get_expr(d.adbin, d.adrelid)
        FROM pg_attribute a LEFT JOIN pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum
        WHERE a.attrelid = {Oid(t)} AND a.attname = {Sql.Text(Bare(column))} AND a.attnum > 0 AND NOT a.attisdropped
        """, r => new Column(r.GetString(0), r.GetBoolean(1), r.IsDBNull(2) ? null : r.GetString(2)), ct)).FirstOrDefault();

    /// <summary>True when even one pass that writes every row stays inside the allowed wait.</summary>
    async Task<bool> Quick(string t)
    {
        var name = Bare(t);
        if (!options.Rows.TryGetValue(name, out var rows) && !rehearsalRows.TryGetValue(name, out rows))
            rehearsalRows[name] = rows = await c.Scalar<long>($"SELECT count(*) FROM {t}", ct);
        return rows / options.WriteRowsPerSecond <= options.MaxBlockSeconds;
    }

    async Task<bool> Rewrites(string sql)
    {
        const string files = "SELECT string_agg(oid::text || ':' || pg_relation_filenode(oid), ',' ORDER BY oid) FROM pg_class WHERE relnamespace = 'public'::regnamespace AND relkind = 'r'";
        await c.Run("BEGIN", ct);
        try
        {
            var was = await c.Scalar<string>(files, ct);
            await c.Run(sql, ct);
            return was != await c.Scalar<string>(files, ct);
        }
        catch (PostgresException) { return false; }
        finally { await c.Run("ROLLBACK", ct); }
    }

    // ---- Writing the script ----

    void Now(string sql, string why) => before.Add(new(sql, why, Kind.Lock));

    void Free(string sql, string why) => before.Add(new(sql, why, Kind.Free));

    void Late(string sql, string why) => after.Add(new(sql, why, Kind.Lock));

    void DropSync(string t, string name) =>
        Late($"DROP TRIGGER {name} ON {t}", $"Contract: from here {oldVersion} cannot come back, because it would not see what the new version writes.");

    static string SyncName(string t, string column) => Ident("sync", t, column);

    static string Ident(string prefix, string t, string column)
    {
        var name = Regex.Replace($"{prefix}_{Bare(t)}_{Bare(column)}".ToLowerInvariant(), @"\W", "_");
        return name.Length > 60 ? name[..60] : name;
    }

    static string Bare(string name) => name.StartsWith('"') ? name[1..^1].Replace("\"\"", "\"") : name.ToLowerInvariant();

    static string Short(string sql)
    {
        sql = Regex.Replace(sql, @"\s+", " ");
        return (sql.Length > 120 ? sql[..117] + "..." : sql) + ";";
    }

    string Render()
    {
        var limit = $"SET lock_timeout = '{Math.Min(options.MaxBlockSeconds, 2).ToString("0.##", CultureInfo.InvariantCulture)}s';";
        var text = new StringBuilder();
        Phase("before rollout", before);
        if (after.Count > 0) Phase($"after rollout, once no {oldVersion} instance is running", after);
        return text.ToString();

        void Phase(string title, List<Line> lines)
        {
            text.Append($"-- phase: {title}\n");
            string? current = null;
            foreach (var line in lines)
            {
                var wanted = line.Kind == Kind.Free ? "SET lock_timeout = 0;" : limit;
                if (wanted != current) text.Append(current = wanted).Append("\n\n");
                var why = string.Concat(line.Why.Split('\n').Select(l => $"-- {l}\n"));
                // The comment has to sit on the statement and not on BEGIN, or the step loses it.
                text.Append(line.Kind == Kind.Transaction ? line.Sql.Replace("BEGIN;\n", $"BEGIN;\n{why}") : why + line.Sql).Append(";\n\n");
            }
        }
    }
}
