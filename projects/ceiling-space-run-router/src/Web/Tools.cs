using System.Diagnostics;
using System.Text.Json;
using Router;

namespace Web;

public static class Tools
{
    /// <summary>
    /// "read FILE..." prints what the reader makes of each drawing, for the measurement script.
    /// "bench N" routes N random floors the plain way and with the search, and prints the counts.
    /// </summary>
    public static void Run(string[] args)
    {
        if (args is ["read", .. var files])
            foreach (var file in files)
                Console.WriteLine(JsonSerializer.Serialize(new { file = Path.GetFileName(file), rows = ScheduleReader.Read(file) }));
        else if (args is ["bench", var count])
            Bench(int.Parse(count));
        else
            Console.Error.WriteLine("known: read FILE..., bench N");
    }

    private static void Bench(int floors)
    {
        int plainAll = 0, searchAll = 0, plainRuns = 0, searchRuns = 0, timedOut = 0, proven = 0;
        var plainMs = new List<double>();
        var searchMs = new List<double>();
        var problems = 0;
        var limits = new Limits();
        for (var seed = 0; seed < floors; seed++)
        {
            var floor = RandomFloors.Make(seed);
            var clock = Stopwatch.StartNew();
            var plain = Solver.Plain(floor, limits);
            plainMs.Add(clock.Elapsed.TotalMilliseconds);
            clock.Restart();
            var found = Solver.Solve(floor, limits);
            searchMs.Add(clock.Elapsed.TotalMilliseconds);
            problems += Api.Judge(floor, found).Count + Api.Judge(floor, plain).Count;
            plainRuns += plain.Fitted;
            searchRuns += found.Fitted;
            if (plain.Fitted == floor.Runs.Count) plainAll++;
            if (found.Fitted == floor.Runs.Count) searchAll++;
            else
            {
                if (found.TimedOut) timedOut++;
                if (floor.Runs.Any(r => Prover.Alone(floor, r) is not null) || Prover.Together(floor, floor.Runs) is not null) proven++;
            }
        }
        static double At(List<double> values, double share) => Math.Round(values.Order().ElementAt((int)((values.Count - 1) * share)));
        Console.WriteLine(JsonSerializer.Serialize(new
        {
            floors,
            runsPerFloor = 12,
            plain = new { allFit = plainAll, runsFitted = plainRuns, medianMs = At(plainMs, 0.5), p95Ms = At(plainMs, 0.95), maxMs = At(plainMs, 1) },
            search = new { allFit = searchAll, runsFitted = searchRuns, medianMs = At(searchMs, 0.5), p95Ms = At(searchMs, 0.95), maxMs = At(searchMs, 1) },
            notAllFit = new { floors = floors - searchAll, withAProof = proven, stoppedByLimit = timedOut },
            checkerProblems = problems,
        }, new JsonSerializerOptions { WriteIndented = true }));
    }
}
