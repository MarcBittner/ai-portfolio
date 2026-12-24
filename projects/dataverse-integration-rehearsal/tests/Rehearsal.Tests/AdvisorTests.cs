using Rehearsal;

namespace Rehearsal.Tests;

public class AdvisorTests
{
    static readonly Assumptions A = new();
    static readonly Job Night = Samples.All[0].Job;

    [Fact]
    public void The_opening_draft_fails_and_the_advice_passes()
    {
        Assert.False(Simulator.Run(Night, Samples.All[0].Draft, A).Passes);
        var advice = Advisor.Advise(Night, A);
        Assert.NotNull(advice.Design);
        Assert.True(Simulator.Run(Night, advice.Design, A).Passes);
        Assert.Equal(1, advice.Design.AppUsers);
        Assert.Equal(Logic.BulkPlugin, advice.Design.Logic);
    }

    [Fact]
    public void The_guided_path_shows_the_numbers_the_readme_names()
    {
        var draft = Simulator.Run(Night, Samples.All[0].Draft, A);
        Assert.Equal((11361, 2032, "03:33"), (draft.Missing, draft.Duplicates, Report.Clock(Night, draft.FinishedMinute)));
        // Worker 6 + key 1 + bulk calls 2 + lanes 1.5 + split and replay 2 + plug-in for bulk 5.
        Assert.Equal(17.5, Advisor.Advise(Night, A).Days);
        // Worker 6 + key 1 + lanes 1.5 + split and replay 2 + one more user 0.5.
        var two = Advisor.Advise(Night with { AllowedAppUsers = 2 }, A);
        Assert.Equal((11d, "01:32"), (two.Days, Report.Clock(Night, two.Outcome!.FinishedMinute)));
    }

    [Fact]
    public void Letting_the_logic_wait_or_a_second_user_changes_the_advice_to_something_cheaper()
    {
        var strict = Advisor.Advise(Night, A);
        var wait = Advisor.Advise(Night with { LogicCanWait = true }, A);
        Assert.Equal(Logic.AfterLoad, wait.Design!.Logic);
        var users = Advisor.Advise(Night with { AllowedAppUsers = 2 }, A);
        Assert.Equal((2, Logic.InSave), (users.Design!.AppUsers, users.Design.Logic));
        Assert.True(wait.Days < strict.Days && users.Days < strict.Days);
    }

    [Fact]
    public void Every_paid_part_of_the_advice_is_there_because_the_run_fails_without_it()
    {
        foreach (var s in Samples.All)
        {
            var advice = Advisor.Advise(s.Job, A);
            Assert.NotNull(advice.Design);
            Assert.All(advice.Parts.Where(p => p.Id != "throttle"), p => Assert.False(p.StillPasses, $"{s.Id}: {p.Name}"));
        }
    }

    [Fact]
    public void A_small_job_gets_a_cloud_flow()
    {
        Assert.Equal(Route.Flow, Advisor.Advise(Samples.All[2].Job, A).Design!.Route);
    }

    [Fact]
    public void A_short_load_may_use_the_whole_window_at_once()
    {
        // 3,000 upserts of 75 ms are 225 s of server time and 3,000 requests: inside one five minute window,
        // so a one minute deadline can hold although 50 rows a second is over the steady 20.
        var job = new Job { Changes = 3000, DeadlineMinutes = 1 };
        var upsert = new Design { Write = Write.Upsert, Parallel = 8 };
        Assert.True(Simulator.Run(job, upsert, A).Passes);
        Assert.True(Advisor.Advise(job, A).Days <= Limits.Days(upsert, A));
    }

    [Fact]
    public void It_does_not_say_impossible_when_another_batch_size_passes()
    {
        var job = new Job { Changes = 6000, DeadlineMinutes = 1, LogicMsPerRow = 900 };
        var bulk = new Design { Write = Write.UpsertMultiple, BatchSize = 100, Parallel = 16, Lanes = true, Logic = Logic.BulkPlugin, FailedRows = FailedRows.SplitAndReplay };
        Assert.True(Simulator.Run(job, bulk, A).Passes);
        Assert.NotNull(Advisor.Advise(job, A).Design);
    }

    [Fact]
    public void When_nothing_passes_it_says_what_would_unlock_it()
    {
        var advice = Advisor.Advise(Night with { DeadlineMinutes = 60, LogicMsPerRow = 900 }, A);
        Assert.Null(advice.Design);
        Assert.NotEmpty(advice.Unlocks);
    }
}
