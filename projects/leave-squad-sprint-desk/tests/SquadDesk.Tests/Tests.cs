using System.Net;
using Microsoft.AspNetCore.Mvc.Testing;
using SquadDesk.Api;
using Xunit;

namespace SquadDesk.Tests;

public class PlannerTests
{
    [Fact]
    public void Forecast_counts_blocked_and_overloaded_work()
    {
        var b = new Squad().Board();
        Assert.Equal(["LV-202", "LV-204", "LV-205", "LV-207", "LV-208"], b.Stories.Where(l => l.AtRisk).Select(l => l.Story.Id));
        Assert.Equal(17, b.PointsAtRisk);
    }

    [Fact]
    public void Giving_the_notice_to_Luis_covers_his_goal_and_removes_risk_from_Mei()
    {
        var s = new Squad();
        Assert.Equal("LV-208", s.Board().Team.Single(t => t.Name == "Luis").SuggestStory);
        var before = s.Board().PointsAtRisk;
        Assert.True(s.Assign("LV-208", "Luis"));
        var after = s.Board();
        Assert.True(after.Team.Single(t => t.Name == "Luis").GoalCovered);
        Assert.Equal(before - 2, after.PointsAtRisk);
    }

    [Fact]
    public void An_event_replaces_the_write_into_another_domain()
    {
        var s = new Squad();
        Assert.Equal(["leave_case"], s.Board().Stories.Single(l => l.Story.Id == "LV-204").Crosses);
        Assert.True(s.UseEvent("LV-204"));
        Assert.Equal(0, s.Board().Crossings);
        Assert.False(s.UseEvent("LV-204"));
    }

    [Fact]
    public void Overwriting_the_rule_changes_past_decisions_and_versions_do_not()
    {
        Assert.Equal(3, Replay.Run("overwrite").Changed);
        Assert.Equal(0, Replay.Run("versioned").Changed);
    }

    [Theory]
    [InlineData("LV-202, LV-204, LV-205, LV-207 and LV-208 are at risk.", null)]
    [InlineData("LV-202 is at risk.", "leaves out")]
    [InlineData("LV-999 LV-202 LV-204 LV-205 LV-207 LV-208", "not in this sprint")]
    [InlineData("28 stories open. LV-202 LV-204 LV-205 LV-207 LV-208", "does not show")]
    [InlineData("On track. LV-202 LV-204 LV-205 LV-207 LV-208", "on track")]
    public void A_model_draft_is_checked_against_the_board(string text, string? reason)
    {
        var why = Update.Check(text, new Squad().Board());
        if (reason is null) Assert.Null(why);
        else Assert.Contains(reason, why);
    }
}

public class ApiTests(WebApplicationFactory<Program> factory) : IClassFixture<WebApplicationFactory<Program>>
{
    [Fact]
    public async Task Actions_apply_once_and_reset_restores()
    {
        var c = factory.CreateClient();
        Assert.Equal(HttpStatusCode.OK, (await c.PostAsync("/api/stories/LV-205/unblock", null)).StatusCode);
        Assert.Equal(HttpStatusCode.Conflict, (await c.PostAsync("/api/stories/LV-205/unblock", null)).StatusCode);
        Assert.Contains("\"blocked\":2", await (await c.PostAsync("/api/reset", null)).Content.ReadAsStringAsync());
    }
}
