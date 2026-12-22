using System.Diagnostics;

namespace BillPay;

public sealed record LoadReport(int Requests, int Payments, int RepeatsAbsorbed, int Paid, int Unconfirmed,
    int ConfirmedByStatusCheck, int Failed, int DoublePayments, bool LedgerBalanced, bool Matches,
    double Seconds, int PerSecond, double P50Ms, double P99Ms);

public static class LoadRun
{
    /// <summary>Runs on a private engine so it never touches the visitor's bills.</summary>
    public static LoadReport Run(int payments, int seed = 7)
    {
        var engine = new Engine();
        var random = new Random(seed);
        string[] markets = ["NZ", "AU", "US", "GB"];
        var bills = Enumerable.Range(0, payments).Select(i =>
        {
            var market = markets[i % markets.Length];
            return new Bill($"L-{i}", $"Supplier {i}", market, market switch { "NZ" => "NZD", "AU" => "AUD", "US" => "USD", _ => "GBP" },
                random.Next(1000, 500_000) / 100m, $"R-{i}", "today", false, false, 0);
        }).ToList();
        var requests = bills.Concat(bills.Where((_, i) => i % 5 == 0)).OrderBy(_ => random.Next()).ToList();

        var latency = new double[requests.Count];
        var repeats = 0;
        var clock = Stopwatch.StartNew();
        Parallel.For(0, requests.Count, new ParallelOptions { MaxDegreeOfParallelism = 16 }, i =>
        {
            if (i == requests.Count / 4) engine.SetHealth("Kestrel", Health.Down);
            if (i == requests.Count / 2) engine.SetHealth("Osprey", Health.LosesReplies);
            if (i == requests.Count * 3 / 4) engine.SetHealth("Kestrel", Health.Up);
            var started = Stopwatch.GetTimestamp();
            if (engine.Pay(requests[i], "bill-pay", "bank").Duplicate) Interlocked.Increment(ref repeats);
            latency[i] = Stopwatch.GetElapsedTime(started).TotalMilliseconds;
        });

        engine.SetHealth("Osprey", Health.Up);
        var open = engine.Read(all => all.Where(p => p.Status == Status.Unconfirmed).Select(p => p.Id).ToList());
        var confirmed = open.Count(id => engine.CheckStatus(id)!.Status == Status.Paid);
        clock.Stop();

        Array.Sort(latency);
        return engine.Read(all =>
        {
            var moved = engine.Providers.Sum(p => p.MoneyMovements);
            var paid = all.Count(p => p.Status == Status.Paid);
            var unconfirmed = all.Count(p => p.Status == Status.Unconfirmed);
            return new LoadReport(requests.Count, all.Count, repeats, paid, unconfirmed, confirmed,
                all.Count(p => p.Status == Status.Failed),
                Math.Max(0, moved - paid - unconfirmed),
                engine.Ledger.Balanced,
                moved == paid + unconfirmed && engine.Ledger.Entries.Count == paid,
                Math.Round(clock.Elapsed.TotalSeconds, 3),
                (int)(requests.Count / clock.Elapsed.TotalSeconds),
                Math.Round(latency[latency.Length / 2], 3),
                Math.Round(latency[latency.Length * 99 / 100], 3));
        });
    }
}
