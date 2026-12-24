using Rehearsal.Api;

namespace Rehearsal.Tests;

/// <summary>Expected numbers are worked out by hand from rows divided by speed.</summary>
public class JudgeTests
{
    static readonly Options Rates = new()
    {
        Rows = new() { ["requests"] = 4_200_000 },
        ScanRowsPerSecond = 1_000_000,
        WriteRowsPerSecond = 50_000,
        MaxBlockSeconds = 2,
        LongestQuerySeconds = 90,
    };

    static Step Step(int index, int unit, long read = 0, long written = 0, string[]? blocked = null, bool after = false) => new()
    {
        Index = index, Unit = unit, AfterRollout = after, InTransaction = true, Sql = $"step {index}",
        LockTimeoutSeconds = 1,
        Work = [new("requests", 20_000, read, written, false)],
        Blocked = [.. blocked ?? []],
        Old = [new("Open", true, null)], New = [new("Open", true, null)],
    };

    static Result Judge(Options options, params Step[] steps)
    {
        var result = new Result { Steps = [.. steps] };
        Rehearsal.Api.Judge.Decide(result, options, "1.0", "1.1");
        return result;
    }

    [Fact]
    public void A_lock_is_held_until_commit_so_later_steps_count()
    {
        // Step 1 is instant but locks; step 2 builds 4.2M index rows (84 s); step 3 reads 4.2M (4.2 s).
        var r = Judge(Rates,
            Step(1, 1, blocked: ["Open"]),
            Step(2, 1, written: 20_000, blocked: ["Open"]),
            Step(3, 1, read: 20_000, blocked: ["Open"]));
        Assert.Equal(88.2, r.WorstBlockSeconds, 3);
        var f = Assert.Single(r.Findings);
        Assert.Equal(("blocked", 1, 3), (f.Kind, f.Step!.Value, f.LastStep!.Value));
    }

    [Fact]
    public void Work_done_before_the_lock_does_not_count()
    {
        // 84 s of work, then the lock is taken by an instant step: nobody waits.
        var r = Judge(Rates, Step(1, 1, written: 20_000), Step(2, 1, blocked: ["Open"]));
        Assert.Equal(0, r.WorstBlockSeconds, 3);
        Assert.Equal(84, r.TotalSeconds, 3);
        Assert.True(r.Ship);
    }

    [Fact]
    public void The_same_steps_in_two_transactions_block_for_the_longer_one_only()
    {
        var r = Judge(Rates, Step(1, 1, written: 20_000, blocked: ["Open"]), Step(2, 2, read: 20_000, blocked: ["Open"]));
        Assert.Equal(84, r.WorstBlockSeconds, 3);
        Assert.Equal(2, r.Findings.Count);
    }

    [Fact]
    public void Fewer_production_rows_change_the_answer()
    {
        // 80,000 rows / 50,000 per second = 1.6 s, inside the 2 s limit.
        var small = Rates with { Rows = new() { ["requests"] = 80_000 } };
        var r = Judge(small, Step(1, 1, written: 20_000, blocked: ["Open"]));
        Assert.Equal(1.6, r.WorstBlockSeconds, 3);
        Assert.True(r.Ship);
    }

    [Theory]
    [InlineData(0, 90, true)]    // waits behind the 90 s report, everyone queues behind it
    [InlineData(2, 90, false)]   // gives up after 2 s
    [InlineData(30, 90, true)]   // gives up after 30 s, still over the limit
    [InlineData(0, 1.5, false)]  // no report runs longer than the limit
    public void An_exclusive_lock_behind_a_long_report_queues_everyone(double timeout, double report, bool found)
    {
        var step = Step(1, 1, blocked: ["Open"]);
        step.LockTimeoutSeconds = timeout;
        step.Locks = [new("requests", "AccessExclusiveLock")];
        var r = Judge(Rates with { LongestQuerySeconds = report }, step);
        Assert.Equal(found, r.Findings.Any(f => f.Kind == "queue"));
        Assert.Equal(timeout == 0 ? report : Math.Min(timeout, report), r.WorstQueueSeconds);
    }

    [Fact]
    public void A_batch_is_judged_by_its_own_size_and_not_by_the_table()
    {
        var step = Step(1, 1, written: 20_000);
        step.BatchRows = 5_000; // 0.1 s
        Assert.True(Judge(Rates, step).Ship);
        step.BatchRows = 200_000; // 4 s
        Assert.Equal("blocked", Assert.Single(Judge(Rates, step).Findings).Kind);
    }

    [Fact]
    public void An_old_query_may_break_only_after_the_rollout()
    {
        var before = Step(1, 1);
        before.Old = [new("Open", false, "column does not exist")];
        Assert.Equal("old_breaks", Assert.Single(Judge(Rates, before).Findings).Kind);

        var after = Step(2, 2, after: true);
        after.Old = before.Old;
        var r = Judge(Rates, Step(1, 1), after);
        Assert.True(r.Ship);
        Assert.Equal(2, r.NoWayBackAt);
    }

    [Fact]
    public void Hidden_writes_end_the_way_back_before_a_query_breaks()
    {
        var trigger = Step(2, 2, after: true);
        trigger.HidesNewWrites = true;
        var column = Step(3, 3, after: true);
        column.Old = [new("Open", false, "column does not exist")];
        Assert.Equal(2, Judge(Rates, Step(1, 1), trigger, column).NoWayBackAt);
    }

    [Fact]
    public void The_new_version_must_work_when_the_rollout_starts()
    {
        var last = Step(2, 2);
        last.New = [new("Open", false, "column does not exist")];
        var firstNotYet = Step(1, 1);
        firstNotYet.New = last.New;
        Assert.Equal(2, Assert.Single(Judge(Rates, firstNotYet, last).Findings).Step);
        Assert.True(Judge(Rates, firstNotYet, Step(2, 2)).Ship);
    }

    [Fact]
    public void A_maintenance_window_forgives_locks_but_not_overtime()
    {
        var step = Step(1, 1, written: 20_000, blocked: ["Open"]);
        step.Old = [new("Open", false, "gone")];
        Assert.True(Judge(Rates with { Mode = Options.Window, WindowMinutes = 2 }, step).Ship);
        Assert.Equal("window", Assert.Single(Judge(Rates with { Mode = Options.Window, WindowMinutes = 1 }, step).Findings).Kind);
    }

    [Fact]
    public void A_concurrent_index_with_a_short_lock_timeout_can_end_up_invalid()
    {
        var step = Step(1, 1);
        step.Concurrent = true;
        step.LockTimeoutSeconds = 2;
        Assert.Equal("index_timeout", Assert.Single(Judge(Rates, step).Findings).Kind);
        step.LockTimeoutSeconds = 0;
        Assert.True(Judge(Rates, step).Ship);
    }

    [Fact]
    public void A_table_without_rehearsal_rows_is_not_proven()
    {
        var step = Step(1, 1);
        step.Work = [new("requests", 0, 0, 0, false)];
        Assert.Equal("not_proven", Assert.Single(Judge(Rates, step).Findings).Kind);
    }
}
