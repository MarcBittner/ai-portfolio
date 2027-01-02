using Microsoft.Data.Sqlite;

namespace LineStop;

public sealed record OrdersCount(int Orders, int PassedAHold, int WrittenTwice, int StuckAfterRelease);

/// <summary>
/// The same presses of three stations and a supervisor in many different orders, sent on separate
/// connections to one database file, some of them at the same moment. The counts are read from the
/// record afterwards. The file is thrown away.
/// </summary>
public static class Orders
{
    static readonly Reading Good = new(10.0m, 58), Bad = new(6.1m, 22);

    public static OrdersCount Run(string path, int orders = 300, int seed = 7, string? stepDoneSql = null)
    {
        var text = new SqliteConnectionStringBuilder { DataSource = path, Pooling = false }.ToString();
        var connections = new List<SqliteConnection>();
        try
        {
            var stores = new Store[4];
            for (var i = 0; i < stores.Length; i++)
            {
                var connection = new SqliteConnection(text);
                connection.Open();
                connections.Add(connection);
                // A throwaway file: losing it costs nothing, so nothing waits for the disk.
                // busy_timeout: SQLite itself waits a millisecond or so for the writer ahead; the library would wait 150.
                Run(connection, "PRAGMA busy_timeout = 5000; PRAGMA journal_mode = WAL; PRAGMA synchronous = OFF;");
                stores[i] = new Store(connection, stepDoneSql);
            }
            stores[0].Create();

            var random = new Random(seed);
            var seen = new HashSet<string>();
            var units = new List<string>();
            for (var order = 0; order < orders; order++)
            {
                var unit = $"T{order:000}";
                units.Add(unit);
                stores[0].StepDone($"{unit}-1", unit, 1, Store.Helper(1));

                var presses = Presses(unit);
                int[] sequence;
                do
                {
                    sequence = Enumerable.Range(0, presses.Length).ToArray();
                    random.Shuffle(sequence);
                } while (!seen.Add(string.Join("", sequence)));

                // One to three presses land at the same moment.
                for (var next = 0; next < sequence.Length;)
                {
                    var together = sequence.Skip(next).Take(random.Next(1, 4)).ToArray();
                    next += together.Length;
                    using var start = new Barrier(together.Length);
                    var threads = together.Select((p, i) => new Thread(() =>
                    {
                        start.SignalAndWait();
                        presses[p](stores[i + 1]);
                    })).ToList();
                    threads.ForEach(t => t.Start());
                    threads.ForEach(t => t.Join());
                }
            }

            var passed = Number(connections[0], Sql.Read("orders-count"));
            var twice = Number(connections[0],
                "SELECT COUNT(*) FROM (SELECT 1 FROM record GROUP BY press_key, kind, COALESCE(try_no, 0) HAVING COUNT(*) > 1)") +
                Number(connections[0], "SELECT COUNT(*) FROM (SELECT 1 FROM record WHERE kind = 'step_done' GROUP BY unit, station HAVING COUNT(*) > 1)");
            var stuck = units.Count(unit => !Finishes(stores[0], unit));
            return new(orders, passed, twice, stuck);
        }
        finally
        {
            connections.ForEach(c => c.Dispose());
            foreach (var file in new[] { path, path + "-wal", path + "-shm" }) File.Delete(file);
        }
    }

    static Action<Store>[] Presses(string unit)
    {
        void Step2(Store s) => s.StepDone($"{unit}-2", unit, 2, Store.Helper(2));
        return
        [
            Step2,
            Step2, // the same press, sent twice
            s => s.RecordReadings($"{unit}-good", unit, 3, Store.Worker, "A", Good),
            s => s.RecordReadings($"{unit}-bad", unit, 3, Store.Worker, "A", Bad),
            s => s.StepDone($"{unit}-old", unit, 3, Store.Worker), // an old screen of station 3
            s => s.StepDone($"{unit}-4", unit, 4, Store.Helper(4)),
            s => s.StepDone($"{unit}-4late", unit, 4, Store.Helper(4)), // opened long ago, pressed now
            s => s.Release($"{unit}-release", unit, 5, Store.Supervisor, Good),
        ];
    }

    /// <summary>After every release, can the unit still get through station 4?</summary>
    static bool Finishes(Store store, string unit)
    {
        while (store.Held(unit, 5))
            if (!store.Release(Guid.NewGuid().ToString("N"), unit, 5, Store.Supervisor, Good).Written) return false;
        store.StepDone(Guid.NewGuid().ToString("N"), unit, 2, Store.Helper(2));
        if (!store.Lines(unit).Any(l => l is { Kind: "step_done", Station: 3 }))
            store.RecordReadings(Guid.NewGuid().ToString("N"), unit, 3, Store.Worker, "A", Good);
        store.StepDone(Guid.NewGuid().ToString("N"), unit, 4, Store.Helper(4));
        return store.Lines(unit).Any(l => l is { Kind: "step_done", Station: 4 });
    }

    static void Run(SqliteConnection connection, string sql)
    {
        using var command = connection.CreateCommand();
        command.CommandText = sql;
        command.ExecuteNonQuery();
    }

    static int Number(SqliteConnection connection, string sql)
    {
        using var command = connection.CreateCommand();
        command.CommandText = sql;
        return Convert.ToInt32(command.ExecuteScalar());
    }
}
