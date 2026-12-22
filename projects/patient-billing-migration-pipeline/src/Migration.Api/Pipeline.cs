using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using Npgsql;
using NpgsqlTypes;

namespace Migration;

public record FileResult(string File, int InExport, int Rejected, int New, int Changed, int Unchanged, int NotReached);

public record Reconciliation(int ExpectedRows, int DatabaseRows, decimal ExpectedBilled, decimal DatabaseBilled)
{
    public bool Matches => ExpectedRows == DatabaseRows && ExpectedBilled == DatabaseBilled;
}

public record RunResult(string Customer, bool DryRun, string Status, List<FileResult> Files, List<Reject> Rejects, Reconciliation? Reconciliation, int BatchesCommitted);

public class Pipeline(NpgsqlDataSource db)
{
    public const int BatchSize = 500;
    readonly SemaphoreSlim gate = new(1, 1);

    public async Task Init()
    {
        await Exec("""
            create table if not exists record(
              customer text not null, kind text not null, legacy_id text not null, parent_id text,
              data jsonb not null, billed numeric(12,2), row_hash text not null,
              primary key (customer, kind, legacy_id));
            create table if not exists onboarding(
              customer text primary key, name text not null, segment text not null,
              signed date not null, first_dry_run date, clean_load date, live date);
            """);
        await using var count = db.CreateCommand("select count(*) from onboarding");
        if ((long)(await count.ExecuteScalarAsync())! == 0) await Reset();
    }

    public async Task Reset()
    {
        await gate.WaitAsync();
        try
        {
            await Exec("truncate record, onboarding");
            foreach (var h in Onboarding.History)
                await Onboarding.Insert(db, h);
            foreach (var c in SampleData.Customers)
                await Onboarding.Insert(db, new(c.Id, c.Name, c.Segment, c.Signed, null, null, null));
        }
        finally
        {
            gate.Release();
        }
    }

    async Task Exec(string sql)
    {
        await using var cmd = db.CreateCommand(sql);
        await cmd.ExecuteNonQueryAsync();
    }

    /// A dry run is the same code as a load, inside one transaction that is rolled back.
    /// A load commits batch by batch; `failAfterBatches` drops the job part way to show what a re-run does.
    public async Task<RunResult> Run(Customer customer, Dictionary<string, string> export, bool dryRun, int? failAfterBatches = null)
    {
        await gate.WaitAsync();
        try
        {
            var rejects = new List<Reject>();
            var checkedFiles = new List<(FileSpec Spec, List<Row> Rows, int Total, int Rejected)>();
            ISet<string>? parents = null;
            foreach (var spec in Contract.Files)
            {
                var (rows, bad, error) = Contract.Check(spec, export[spec.Name], parents, SampleData.Today);
                if (error != null) throw new InvalidDataException($"{spec.Name}: {error}");
                rejects.AddRange(bad);
                checkedFiles.Add((spec, rows, rows.Count + bad.Count, bad.Count));
                parents = rows.Select(r => r.LegacyId).ToHashSet();
            }

            var results = new List<FileResult>();
            var committed = 0;
            var interrupted = false;
            await using var conn = await db.OpenConnectionAsync();
            var tx = await conn.BeginTransactionAsync();
            foreach (var (spec, rows, total, rejected) in checkedFiles)
            {
                int added = 0, changed = 0, done = 0;
                foreach (var batch in rows.Chunk(BatchSize))
                {
                    if (!dryRun && failAfterBatches == committed) interrupted = true;
                    if (interrupted) break;
                    var (a, u) = await Upsert(conn, tx, customer.Id, spec.Name, batch);
                    added += a;
                    changed += u;
                    done += batch.Length;
                    if (!dryRun)
                    {
                        await tx.CommitAsync();
                        await tx.DisposeAsync();
                        tx = await conn.BeginTransactionAsync();
                        committed++;
                    }
                }
                results.Add(new(spec.Name, total, rejected, added, changed, done - added - changed, rows.Count - done));
            }
            await tx.RollbackAsync();
            await tx.DisposeAsync();

            Reconciliation? check = null;
            if (!dryRun)
            {
                var expected = checkedFiles.SelectMany(f => f.Rows).ToList();
                var money = expected.Sum(r => Billed(r) ?? 0m);
                await using var cmd = db.CreateCommand("select count(*)::int, coalesce(sum(billed),0) from record where customer = $1");
                cmd.Parameters.AddWithValue(customer.Id);
                await using var reader = await cmd.ExecuteReaderAsync();
                await reader.ReadAsync();
                check = new(expected.Count, reader.GetInt32(0), money, reader.GetDecimal(1));
            }

            var status = dryRun ? "dry run, nothing written" : interrupted ? "interrupted" : check!.Matches ? "loaded and reconciled" : "loaded, totals differ";
            if (dryRun) await Onboarding.Stamp(db, customer.Id, "first_dry_run", SampleData.Today);
            else if (!interrupted && check!.Matches) await Onboarding.Stamp(db, customer.Id, "clean_load", SampleData.Today);
            return new(customer.Id, dryRun, status, results, rejects, check, committed);
        }
        finally
        {
            gate.Release();
        }
    }

    static decimal? Billed(Row r) => r.Values.TryGetValue("billed", out var v) ? decimal.Parse(v, CultureInfo.InvariantCulture) : null;

    static string Hash(Row r) =>
        Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(string.Join('\u001f', r.Values.OrderBy(p => p.Key, StringComparer.Ordinal).Select(p => p.Value)))));

    static async Task<(int Added, int Changed)> Upsert(NpgsqlConnection conn, NpgsqlTransaction tx, string customer, string kind, Row[] rows)
    {
        await using var cmd = new NpgsqlCommand("""
            insert into record(customer, kind, legacy_id, parent_id, data, billed, row_hash)
            select $1, $2, * from unnest($3, $4, $5::jsonb[], $6, $7)
            on conflict (customer, kind, legacy_id) do update
              set parent_id = excluded.parent_id, data = excluded.data, billed = excluded.billed, row_hash = excluded.row_hash
              where record.row_hash <> excluded.row_hash
            returning (xmax = 0)
            """, conn, tx);
        cmd.Parameters.AddWithValue(customer);
        cmd.Parameters.AddWithValue(kind);
        cmd.Parameters.AddWithValue(rows.Select(r => r.LegacyId).ToArray());
        cmd.Parameters.Add(new NpgsqlParameter { Value = rows.Select(r => r.Parent).ToArray(), NpgsqlDbType = NpgsqlDbType.Array | NpgsqlDbType.Text });
        cmd.Parameters.AddWithValue(rows.Select(r => System.Text.Json.JsonSerializer.Serialize(r.Values)).ToArray());
        cmd.Parameters.Add(new NpgsqlParameter { Value = rows.Select(Billed).ToArray(), NpgsqlDbType = NpgsqlDbType.Array | NpgsqlDbType.Numeric });
        cmd.Parameters.AddWithValue(rows.Select(Hash).ToArray());
        int added = 0, changed = 0;
        await using var reader = await cmd.ExecuteReaderAsync();
        while (await reader.ReadAsync())
            if (reader.GetBoolean(0)) added++;
            else changed++;
        return (added, changed);
    }
}
