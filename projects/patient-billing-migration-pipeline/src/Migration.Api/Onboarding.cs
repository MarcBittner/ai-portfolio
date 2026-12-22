using Npgsql;

namespace Migration;

public record OnboardingRow(string Customer, string Name, string Segment, DateOnly Signed, DateOnly? FirstDryRun, DateOnly? CleanLoad, DateOnly? Live);

public record SegmentReport(string Segment, int Live, int InProgress, double? MedianDays, int? LongestDays, double? ToDryRun, double? DryRunToClean, double? CleanToLive);

public static class Onboarding
{
    static OnboardingRow Past(int n, string segment, int toDry, int toClean, int toLive)
    {
        var signed = new DateOnly(2025, 6, 2).AddDays(n * 23);
        return new($"past-{n}", $"Earlier provider {n}", segment, signed, signed.AddDays(toDry), signed.AddDays(toDry + toClean), signed.AddDays(toDry + toClean + toLive));
    }

    public static readonly OnboardingRow[] History =
    [
        Past(1, "Enterprise", 19, 41, 16), Past(2, "Small business", 9, 14, 6), Past(3, "Enterprise", 24, 52, 21),
        Past(4, "Small business", 7, 11, 5), Past(5, "Small business", 12, 22, 9), Past(6, "Enterprise", 15, 33, 12),
        Past(7, "Small business", 6, 9, 4), Past(8, "Enterprise", 21, 38, 18),
    ];

    public static double? Median(IEnumerable<int> values)
    {
        var v = values.Order().ToList();
        return v.Count == 0 ? null : (v[(v.Count - 1) / 2] + v[v.Count / 2]) / 2.0;
    }

    public static List<SegmentReport> Report(IReadOnlyList<OnboardingRow> rows) =>
        rows.GroupBy(r => r.Segment).OrderBy(g => g.Key).Select(g =>
        {
            var live = g.Where(r => r.Live != null).ToList();
            var days = live.Select(r => r.Live!.Value.DayNumber - r.Signed.DayNumber).ToList();
            double? Stage(Func<OnboardingRow, (DateOnly? From, DateOnly? To)> pick) =>
                Median(live.Select(pick).Where(p => p.From != null && p.To != null).Select(p => p.To!.Value.DayNumber - p.From!.Value.DayNumber));
            return new SegmentReport(g.Key, live.Count, g.Count() - live.Count, Median(days), days.Count == 0 ? null : days.Max(),
                Stage(r => (r.Signed, r.FirstDryRun)), Stage(r => (r.FirstDryRun, r.CleanLoad)), Stage(r => (r.CleanLoad, r.Live)));
        }).ToList();

    public static async Task<List<OnboardingRow>> All(NpgsqlDataSource db)
    {
        await using var cmd = db.CreateCommand("select customer, name, segment, signed, first_dry_run, clean_load, live from onboarding order by signed");
        await using var r = await cmd.ExecuteReaderAsync();
        var rows = new List<OnboardingRow>();
        DateOnly? Date(int i) => r.IsDBNull(i) ? null : r.GetFieldValue<DateOnly>(i);
        while (await r.ReadAsync())
            rows.Add(new(r.GetString(0), r.GetString(1), r.GetString(2), r.GetFieldValue<DateOnly>(3), Date(4), Date(5), Date(6)));
        return rows;
    }

    public static async Task Insert(NpgsqlDataSource db, OnboardingRow row)
    {
        await using var cmd = db.CreateCommand("insert into onboarding values ($1, $2, $3, $4, $5, $6, $7) on conflict do nothing");
        foreach (var v in new object?[] { row.Customer, row.Name, row.Segment, row.Signed, row.FirstDryRun, row.CleanLoad, row.Live })
            cmd.Parameters.AddWithValue(v ?? DBNull.Value);
        await cmd.ExecuteNonQueryAsync();
    }

    /// Records the first time a milestone is reached. `live` needs a clean load first.
    public static async Task<bool> Stamp(NpgsqlDataSource db, string customer, string column, DateOnly on)
    {
        if (column is not ("first_dry_run" or "clean_load" or "live")) throw new ArgumentException(column);
        var guard = column == "live" ? " and clean_load is not null" : "";
        await using var cmd = db.CreateCommand($"update onboarding set {column} = coalesce({column}, $2) where customer = $1{guard}");
        cmd.Parameters.AddWithValue(customer);
        cmd.Parameters.AddWithValue(on);
        return await cmd.ExecuteNonQueryAsync() == 1;
    }
}
