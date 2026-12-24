using Rehearsal;

namespace Rehearsal.Tests;

public class LimitsTests
{
    static readonly Assumptions A = new();

    [Fact]
    public void Plugin_time_caps_the_speed_whatever_the_batch_size()
    {
        // 1200 s of server time per 300 s is 4 s of work per second.
        // Single upsert: 30 + 45 + 350 = 425 ms, so 4 / 0.425 = 9.41 rows a second.
        // Batch of 100: (30 + 100 * 12 + 100 * 350) / 100 = 362.3 ms, so 11.04. Batching buys 17%, not 100x.
        var job = new Job { LogicMsPerRow = 350 };
        Assert.Equal(9.41, Cap(job, new Design { Write = Write.Upsert, Parallel = 40 }, "execution"), 2);
        Assert.Equal(11.04, Cap(job, new Design { Write = Write.UpsertMultiple, BatchSize = 100, Parallel = 40 }, "execution"), 2);
    }

    [Fact]
    public void Lookup_then_write_spends_two_requests_per_row()
    {
        // 6000 / 300 = 20 requests a second.
        Assert.Equal(10, Cap(new Job(), new Design { Write = Write.LookupThenWrite }, "requests"), 3);
        Assert.Equal(20, Cap(new Job(), new Design { Write = Write.Upsert }, "requests"), 3);
        Assert.Equal(40, Cap(new Job(), new Design { Write = Write.Upsert, AppUsers = 2 }, "requests"), 3);
    }

    [Fact]
    public void Own_workers_cap_the_speed_when_there_are_few()
    {
        // 4 workers, each 40 ms network + 75 ms server = 115 ms a row: 34.78 rows a second.
        Assert.Equal(34.78, Cap(new Job(), new Design { Write = Write.Upsert, Parallel = 4 }, "workers"), 2);
    }

    [Fact]
    public void Bulk_plugin_runs_at_a_share_of_the_time_and_after_load_costs_nothing_in_the_save()
    {
        var job = new Job { LogicMsPerRow = 200 };
        var d = new Design { Write = Write.UpsertMultiple, BatchSize = 100 };
        Assert.Equal(30 + 1200 + 20000, Limits.ServerMs(d, job, A, 100));
        Assert.Equal(30 + 1200 + 3000, Limits.ServerMs(d with { Logic = Logic.BulkPlugin }, job, A, 100));
        Assert.Equal(30 + 1200, Limits.ServerMs(d with { Logic = Logic.AfterLoad }, job, A, 100));
    }

    [Fact]
    public void The_flow_allowance_only_sets_the_speed_when_the_job_does_not_fit_in_a_day()
    {
        // A look-up costs one request on top of the 3 of a row: 40,000 / 4 = 10,000 rows a day.
        var flow = new Design { Route = Route.Flow, Write = Write.LookupThenWrite, Parallel = 20 };
        string Says(int changes)
        {
            var j = new Job { Changes = changes, ArriveOverMinutes = 120, DeadlineMinutes = 15 };
            return Report.Judge(j, flow, A, Simulator.Run(j, flow, A)).Bottleneck;
        }
        Assert.Equal("The flow stays inside its daily request allowance: 9,000 of 10,000 rows.", Says(9000));
        Assert.Contains("sets the speed", Says(10500));
        Assert.Equal(10000 / 7200.0, Cap(new Job { Changes = 9000, ArriveOverMinutes = 120 }, flow, "allowance"), 3);
    }

    [Fact]
    public void Build_days_add_up()
    {
        // worker 6 + key 1 + bulk 2 + lanes 1.5 + split 2 + bulk plug-in 5 + one extra user 0.5
        var d = new Design { Write = Write.UpsertMultiple, Lanes = true, FailedRows = FailedRows.SplitAndReplay, Logic = Logic.BulkPlugin, AppUsers = 2 };
        Assert.Equal(18, Limits.Days(d, A));
        Assert.Equal(3, Limits.Days(new Design { Route = Route.Flow }, A));
    }

    static double Cap(Job j, Design d, string id) => Limits.Caps(d, j, A).Single(c => c.Id == id).RowsPerSecond;
}
