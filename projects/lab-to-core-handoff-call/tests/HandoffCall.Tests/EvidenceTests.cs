using Xunit;
using static HandoffCall.Tests.Make;

namespace HandoffCall.Tests;

public class EvidenceTests
{
    static CellView Only(Capability c) => Assert.Single(Assert.Single(Evidence.Judge(c)).Cells);

    static readonly Commit[] Two = [Commit("a1", 1, "Ana", "src/Broker/Token.cs"), Commit("b2", 2, "agent-7", "src/Broker/Token.cs", "README.md")];

    [Theory]
    [InlineData("src/Broker/", "src/Broker/Token.cs", true)]
    [InlineData("src/Broker", "src/Broker/Token.cs", true)]
    [InlineData("src/Broker", "src/BrokerTools/Token.cs", false)]
    [InlineData("src/Broker/Token.cs", "src/Broker/Token.cs", true)]
    [InlineData("SRC\\Broker\\", "src/Broker/Token.cs", true)]
    [InlineData("*.bicep", "infra/scale.bicep", true)]
    [InlineData("src/*/Token.cs", "src/Broker/Token.cs", true)]
    [InlineData("src/*/Token.cs", "src/A/B/Token.cs", false)]
    public void A_watch_covers_a_folder_a_file_or_a_pattern(string watch, string file, bool expected) =>
        Assert.Equal(expected, Evidence.Matches(watch, file));

    [Fact]
    public void A_pass_stops_counting_when_a_later_change_touches_what_it_depends_on()
    {
        var cell = Only(Capability(commits: Two, criteria: [Needs("K", ["src/Broker/"])], runs: [Run("r", "K", "a1", 1)]));
        Assert.Equal(CellState.Stale, cell.State);
        Assert.Equal("b2", cell.BrokenBy);
        Assert.Equal("src/Broker/Token.cs", cell.File);
    }

    [Fact]
    public void A_pass_survives_changes_elsewhere() =>
        Assert.Equal(CellState.Holds, Only(Capability(commits: Two, criteria: [Needs("K", ["src/Api/"])], runs: [Run("r", "K", "a1", 1)])).State);

    [Fact]
    public void The_scorecard_tick_stays_when_the_proof_is_gone() =>
        Assert.True(Assert.Single(Evidence.Judge(Capability(commits: Two, criteria: [Needs("K", ["src/Broker/"])], runs: [Run("r", "K", "a1", 1)]))).Ticked);

    [Fact]
    public void A_smaller_load_than_promised_is_not_proof() =>
        Assert.Equal(CellState.SmallScale, Only(Capability(commits: Two, criteria: [Needs("K", ["x/"], sessions: 500)], runs: [Run("r", "K", "b2", 2, sessions: 40)])).State);

    [Fact]
    public void A_failure_beyond_the_promised_load_does_not_count_against_it() =>
        Assert.Equal(CellState.Holds, Only(Capability(commits: Two, criteria: [Needs("K", ["x/"], sessions: 500)],
            runs: [Run("r", "K", "b2", 2, sessions: 500), Run("s", "K", "b2", 2, pass: false, sessions: 900)])).State);

    [Fact]
    public void An_agent_that_tests_its_own_code_proves_nothing_until_a_person_reads_the_test()
    {
        Criterion[] k = [Needs("K", ["src/Broker/"])];
        Assert.Equal(CellState.OwnWork, Only(Capability(commits: Two, criteria: k, runs: [Run("r", "K", "b2", 2, by: "agent-7")])).State);
        Assert.Equal(CellState.Holds, Only(Capability(commits: Two, criteria: k, runs: [Run("r", "K", "b2", 2, by: "agent-7", reviewed: "Ana")])).State);
        Assert.Equal(CellState.Holds, Only(Capability(commits: Two, criteria: k, runs: [Run("r", "K", "b2", 2, by: "agent-9")])).State);
        Assert.Equal(CellState.OwnWork, Only(Capability(commits: Two, criteria: k, runs: [Run("r", "K", "b2", 2, by: "agent-7", reviewed: "agent-9")])).State);
    }

    [Fact]
    public void Running_again_until_it_passes_is_not_proof() =>
        Assert.Equal(CellState.Unstable, Only(Capability(commits: Two, criteria: [Needs("K", ["src/Broker/"])],
            runs: [Run("r", "K", "b2", 2, pass: false), Run("s", "K", "b2", 3)])).State);

    [Theory]
    [InlineData("tidy the token cache", CellState.Failed)]
    [InlineData("fixes K: renew the token", CellState.Retest)]
    [InlineData("fixes K2", CellState.Failed)]
    public void A_failure_stays_until_a_change_says_it_fixes_it_and_then_waits_for_a_new_run(string summary, CellState expected) =>
        Assert.Equal(expected, Only(Capability(commits: [Two[0], Two[1] with { Summary = summary }], criteria: [Needs("K", ["src/Broker/"])],
            runs: [Run("r", "K", "a1", 1, pass: false)])).State);

    [Fact]
    public void A_path_can_be_watched_for_one_platform_alone()
    {
        var k = Assert.Single(Evidence.Judge(Capability(commits: Two, criteria: [Needs("K", ["macOS: src/Broker/", "src/Api/"], on: ["Windows", "macOS"])],
            runs: [Run("r", "K", "a1", 1, on: ["Windows", "macOS"])])));
        Assert.Equal([CellState.Holds, CellState.Stale], k.Cells.Select(x => x.State));
    }

    [Fact]
    public void Each_platform_needs_its_own_proof()
    {
        var k = Assert.Single(Evidence.Judge(Capability(commits: Two, criteria: [Needs("K", ["x/"], on: ["Windows", "macOS", "Linux"])],
            runs: [Run("r", "K", "b2", 2), Run("s", "K", "b2", 2, pass: false, on: ["Linux"])])));
        Assert.Equal([CellState.Holds, CellState.NeverShown, CellState.Failed], k.Cells.Select(x => x.State));
        Assert.Equal(CellState.Failed, k.State);
    }
}
