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
    public void When_nothing_passes_it_says_what_would_unlock_it()
    {
        var advice = Advisor.Advise(Night with { DeadlineMinutes = 60, LogicMsPerRow = 900 }, A);
        Assert.Null(advice.Design);
        Assert.NotEmpty(advice.Unlocks);
    }
}
