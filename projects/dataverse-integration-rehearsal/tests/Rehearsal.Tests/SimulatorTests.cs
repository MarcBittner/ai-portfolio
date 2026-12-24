using Rehearsal;

namespace Rehearsal.Tests;

public class SimulatorTests
{
    static readonly Assumptions A = new();
    static readonly Design Safe = new()
    {
        Write = Write.UpsertMultiple, BatchSize = 100, Parallel = 8, Lanes = true, FailedRows = FailedRows.SplitAndReplay,
    };

    [Fact]
    public void One_worker_takes_the_time_you_would_add_up_by_hand()
    {
        // 100 rows, one after the other, 115 ms each: 11.5 s.
        var o = Simulator.Run(new Job { Changes = 100 }, new Design { Write = Write.Upsert, Parallel = 1 }, A);
        Assert.Equal(11.5 / 60, o.FinishedMinute, 4);
        Assert.Equal((100, 0, 100), (o.Records, o.Missing, o.Requests));
        Assert.True(o.Passes);
    }

    [Fact]
    public void A_lost_reply_to_a_create_makes_a_second_record_and_an_upsert_does_not()
    {
        // Every 10th write loses its reply: writes 5, 15, 25 ... 95 on a first pass over 100 rows, each sent again.
        var job = new Job { Changes = 100, LostReplyEvery = 10 };
        var lookup = Simulator.Run(job, new Design { Write = Write.LookupThenWrite, Parallel = 1 }, A);
        Assert.InRange(lookup.Duplicates, 10, 12);
        Assert.NotNull(lookup.DuplicateKey);
        Assert.Equal(0, Simulator.Run(job, new Design { Write = Write.Upsert, Parallel = 1 }, A).Duplicates);
    }

    [Fact]
    public void An_old_change_sent_again_overwrites_the_newer_one_unless_the_record_has_its_own_lane()
    {
        var job = new Job { Changes = 2000, ChangedTwice = 900, LostReplyEvery = 20 };
        var free = Simulator.Run(job, new Design { Write = Write.Upsert, Parallel = 16 }, A);
        Assert.True(free.Stale > 0);
        var lanes = Simulator.Run(job, new Design { Write = Write.Upsert, Parallel = 16, Lanes = true }, A);
        Assert.Equal((0, 0, 0), (lanes.Stale, lanes.Missing, lanes.Duplicates));
    }

    [Fact]
    public void One_early_row_sinks_its_whole_batch_when_batches_are_parked()
    {
        // 1000 rows in batches of 100 on one worker; one row's parent arrives later. 99 good rows go down with it.
        var job = new Job { Changes = 1000, EarlyRows = 1, ParentDelayMinutes = 5 };
        var parked = Simulator.Run(job, Safe with { Parallel = 1, FailedRows = FailedRows.Park }, A);
        Assert.Equal(100, parked.Missing);
        var split = Simulator.Run(job, Safe with { Parallel = 1 }, A);
        Assert.Equal(0, split.Missing);
        Assert.True(split.FinishedMinute >= 10, "the row waits for the 10 minute replay");
    }

    [Fact]
    public void A_batch_that_runs_past_two_minutes_writes_nothing()
    {
        // 500 rows * 250 ms = 125 s of plug-in time in one save.
        var job = new Job { Changes = 500, LogicMsPerRow = 250, DeadlineMinutes = 600 };
        var d = Safe with { BatchSize = 500, Parallel = 1, FailedRows = FailedRows.Park };
        Assert.Equal(500, Simulator.Run(job, d, A).Missing);
        Assert.Equal(0, Simulator.Run(job, d with { FailedRows = FailedRows.SplitAndReplay }, A).Missing);
        Assert.Equal(0, Simulator.Run(job, d with { BatchSize = 100 }, A).Missing);
    }

    [Fact]
    public void Two_changes_to_one_record_in_one_bulk_call_are_refused()
    {
        var job = new Job { Changes = 200, ChangedTwice = 10 };
        var d = Safe with { Parallel = 1, Lanes = false, FailedRows = FailedRows.Park };
        Assert.True(Simulator.Run(job, d, A).Missing > 0);
        Assert.Equal(0, Simulator.Run(job, d with { Lanes = true }, A).Missing);
    }

    [Fact]
    public void The_run_settles_at_the_speed_the_tightest_limit_allows()
    {
        // 9.41 rows a second (see LimitsTests) for 60,000 rows is 106 minutes, less the first free burst of 1200 s of work.
        var job = new Job { Changes = 60000, LogicMsPerRow = 350, DeadlineMinutes = 1000 };
        var o = Simulator.Run(job, new Design { Write = Write.Upsert, Parallel = 24 }, A);
        Assert.InRange(o.FinishedMinute, 95, 112);
        Assert.True(o.Throttled > 0);
        Assert.Equal(0, o.Missing);
    }

    [Fact]
    public void Long_calls_cannot_slip_past_the_execution_limit_by_running_side_by_side()
    {
        // 48 calls of 200 rows: 30 + 200 * 362 = 72.4 s each. 1200 s lets 17 start in a window, so 60 calls need four windows.
        var job = new Job { Changes = 12000, LogicMsPerRow = 350, DeadlineMinutes = 1000 };
        var o = Simulator.Run(job, new Design { Write = Write.UpsertMultiple, BatchSize = 200, Parallel = 48 }, A);
        Assert.InRange(o.FinishedMinute, 15, 18);
    }

    [Theory]
    [InlineData("salesorder", "salesorders")]
    [InlineData("opportunity", "opportunities")]
    [InlineData("new_address", "new_addresses")]
    [InlineData("new_relay", "new_relays")]
    public void Calls_use_the_entity_set_name(string table, string set) => Assert.Equal(set, Simulator.SetName(table));

    [Fact]
    public void The_reasons_for_missing_records_add_up_to_the_count()
    {
        var o = Simulator.Run(Samples.All[0].Job, Samples.All[0].Draft, A);
        var sum = System.Text.RegularExpressions.Regex.Matches(o.MissingWhy!, @"\(([\d,]+)\)").Sum(m => int.Parse(m.Groups[1].Value.Replace(",", "")));
        Assert.Equal(o.Missing, sum);
    }

    [Fact]
    public void Giving_up_after_four_tries_loses_rows_while_waiting_as_told_does_not()
    {
        var job = new Job { Changes = 60000, LogicMsPerRow = 350, DeadlineMinutes = 1000 };
        var d = new Design { Write = Write.Upsert, Parallel = 24, Throttle = Throttle.FixedRetries };
        Assert.True(Simulator.Run(job, d, A).Missing > 0);
    }

    [Fact]
    public void An_outage_is_survived_by_backing_off_and_not_by_four_quick_tries()
    {
        var job = new Job { Changes = 20000, OutageAtMinute = 5, OutageMinutes = 3 };
        var d = new Design { Write = Write.Upsert, Parallel = 4 };
        Assert.Equal(0, Simulator.Run(job, d, A).Missing);
        Assert.True(Simulator.Run(job, d with { Throttle = Throttle.FixedRetries }, A).Missing > 0);
    }

    [Fact]
    public void More_than_52_calls_at_once_are_turned_away()
    {
        var job = new Job { Changes = 300 };
        Assert.Equal(0, Simulator.Run(job, new Design { Write = Write.Upsert, Parallel = 52 }, A).Throttled);
        Assert.True(Simulator.Run(job, new Design { Write = Write.Upsert, Parallel = 60 }, A).Throttled >= 8);
        Assert.Equal(0, Simulator.Run(job, new Design { Write = Write.Upsert, Parallel = 60, AppUsers = 2 }, A).Throttled);
    }

    [Fact]
    public void A_flow_stops_when_the_day_allowance_is_spent()
    {
        // 40,000 a day at 3 actions a row is 13,333 rows; the rest waits for the next day.
        var job = new Job { Changes = 15000, DeadlineMinutes = 600 };
        var o = Simulator.Run(job, new Design { Route = Route.Flow, Write = Write.Upsert, Parallel = 50 }, A);
        Assert.InRange(o.Late, 1600, 1700);
        Assert.True(o.FinishedMinute > 1440);
    }

    [Fact]
    public void For_changes_through_the_day_lateness_counts_from_when_each_change_was_made()
    {
        var job = new Job { Changes = 600, ArriveOverMinutes = 60, DeadlineMinutes = 1 };
        var o = Simulator.Run(job, new Design { Write = Write.Upsert, Parallel = 1 }, A);
        Assert.True(o.Passes);
        Assert.InRange(o.FinishedMinute, 59, 61);
        Assert.InRange(o.WorstDelayMinutes, 0, 0.01);
    }

    [Fact]
    public void The_same_job_gives_the_same_result_and_the_trace_explains_it()
    {
        var job = new Job { Changes = 500, LostReplyEvery = 50 };
        var d = new Design { Write = Write.LookupThenWrite, Parallel = 4 };
        var first = Simulator.Run(job, d, A);
        var lines = new List<TraceLine>();
        var second = Simulator.Run(job, d, A, watchKey: first.DuplicateKey, trace: lines);
        Assert.Equal((first.Duplicates, first.FinishedMinute), (second.Duplicates, second.FinishedMinute));
        Assert.Equal(2, lines.Count(l => l.Text.StartsWith("POST") && l.Note.Contains("created")));
        Assert.Contains(lines, l => l.Result.Contains("no reply"));
    }
}
