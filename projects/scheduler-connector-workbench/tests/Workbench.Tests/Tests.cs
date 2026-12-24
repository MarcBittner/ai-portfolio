using System.Net;
using System.Net.Http.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using Workbench;

namespace Workbench.Tests;

public class EngineTests
{
    public static TheoryData<string> Systems => new(Connector.All.Select(c => c.Id));

    [Theory, MemberData(nameof(Systems))]
    public async Task Default_settings_pass_every_contract_situation(string system)
    {
        var checks = await Drafting.Contract(system, Settings.Default(system));
        Assert.Equal(Faults.All.Count, checks.Count);
        Assert.All(checks, c => Assert.True(c.Passed, $"{c.Name}: {c.Detail}"));
    }

    [Theory, MemberData(nameof(Systems))]
    public async Task A_lost_reply_starts_one_run_in_the_engine(string system)
    {
        var engine = await Engine.Run(Connector.Get_(system), Settings.Default(system), "lost_reply", "t");
        var script = await Engine.QuickScript(Connector.Get_(system), Settings.Default(system), "lost_reply", "t");
        Assert.Equal((Exit.Success, 1, Simulator.RowsPerRun), (engine.ExitCode, engine.RemoteRuns, engine.RowsLoaded));
        Assert.Equal(2, script.RemoteRuns);
    }

    [Fact]
    public async Task A_hung_job_is_cancelled_on_the_target()
    {
        var r = await Engine.Run(Connector.Get_("databricks"), Settings.Default("databricks"), "job_hangs", "t");
        Assert.Equal(Exit.TimedOut, r.ExitCode);
        Assert.False(r.LeftRunning);
    }

    [Fact]
    public async Task A_timeout_shorter_than_the_job_fails_the_contract()
    {
        var checks = await Drafting.Contract("erp", Settings.Default("erp") with { TimeoutMinutes = 2 });
        Assert.Contains(checks, c => !c.Passed);
    }

    [Fact]
    public async Task A_broken_step_holds_the_steps_after_it()
    {
        var steps = await Chain.Run(1, "job_fails");
        Assert.Equal(Exit.Success, steps[0].ExitCode);
        Assert.Equal(Exit.Failed, steps[1].ExitCode);
        Assert.All(steps.Skip(2), s => Assert.Equal("Not started", s.State));
    }

    [Fact]
    public void Asks_from_two_or_more_customers_without_a_setting_are_marked_for_the_product()
    {
        Assert.Equal(2, Product.Findings().Count(f => f.Verdict == "Build into the product"));
    }
}

public class DraftingTests
{
    private const string Note = "Run SALES.LOAD_DAILY in Snowflake. Month end can take 3 hours. The password is Winter2026!";

    private static Func<string, string, Task<(string, string)>> Model(string reply, List<string>? seen = null) => (_, prompt) =>
    {
        seen?.Add(prompt);
        return Task.FromResult((reply, "test model"));
    };

    private static string Reply(int timeout) =>
        $$"""{"system":"snowflake","target":"SALES.LOAD_DAILY","timeoutMinutes":{{timeout}},"pollSeconds":30,"maxAttempts":4,"partialIsWarning":false}""";

    [Fact]
    public async Task A_grounded_draft_is_accepted_and_the_password_never_reaches_the_model()
    {
        var seen = new List<string>();
        var draft = await Drafting.Make(Note, Model(Reply(180), seen));
        Assert.True(draft.Accepted);
        Assert.True(draft.SecretRemoved);
        Assert.DoesNotContain("Winter2026", seen.Single());
    }

    [Fact]
    public async Task An_invented_number_is_rejected()
    {
        var draft = await Drafting.Make(Note, Model(Reply(95)));
        Assert.False(draft.Accepted);
        Assert.Contains(draft.Checks, c => c.Name == "Numbers come from the note" && !c.Passed);
    }

    [Fact]
    public async Task A_draft_that_misses_the_warning_rule_is_rejected()
    {
        var draft = await Drafting.Make(Note + " Rejected rows should only warn us.", Model(Reply(180)));
        Assert.Contains(draft.Checks, c => c.Name == "Warning rule matches the note" && !c.Passed);
    }

    [Fact]
    public async Task A_reply_that_is_not_json_falls_back_to_rules_and_says_so()
    {
        var draft = await Drafting.Make(Note, Model("sorry"));
        Assert.Equal("Keyword rules (no model)", draft.Source);
        Assert.NotNull(draft.Fallback);
        Assert.Equal(180, draft.Settings!.TimeoutMinutes);
    }
}

public class ApiTests(WebApplicationFactory<Program> factory) : IClassFixture<WebApplicationFactory<Program>>
{
    [Fact]
    public async Task Health_page_and_run_answer()
    {
        var client = factory.CreateClient();
        Assert.Equal(HttpStatusCode.OK, (await client.GetAsync("/health")).StatusCode);
        Assert.Contains("Scheduler connector workbench", await client.GetStringAsync("/"));
        var run = await client.PostAsJsonAsync("/api/run", new { system = "airflow", fault = "lost_reply", customer = "" });
        Assert.Equal(HttpStatusCode.OK, run.StatusCode);
        var bad = await client.PostAsJsonAsync("/api/run", new { system = "cobol", fault = "none" });
        Assert.Equal(HttpStatusCode.BadRequest, bad.StatusCode);
    }
}
