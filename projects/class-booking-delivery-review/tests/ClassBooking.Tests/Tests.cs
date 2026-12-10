using ClassBooking.Api;
using Xunit;

public class BookingTests
{
    private static BookingStore Store(int capacity) =>
        new(Path.Combine(Path.GetTempPath(), $"t-{Guid.NewGuid():N}.db"), capacity);

    [Fact]
    public void Same_key_returns_the_same_reservation()
    {
        var s = Store(5);
        var first = s.Reserve("Ana", "k");
        var again = s.Reserve("Ana", "k");
        Assert.Equal(first.Id, again.Id);
        Assert.True(again.Replayed);
        Assert.Equal(1, s.Roster().Confirmed);
    }

    [Fact]
    public void Key_reused_for_another_member_is_refused()
    {
        var s = Store(5);
        s.Reserve("Ana", "k");
        Assert.Throws<KeyReusedException>(() => s.Reserve("Ben", "k"));
    }

    [Fact]
    public void Without_a_key_retries_double_book() => Assert.Equal(4, Scenarios.Retry(protect: false).Roster.Confirmed);

    [Fact]
    public void Concurrent_requests_never_overbook()
    {
        for (var i = 0; i < 5; i++) Assert.True(Scenarios.Rush().Ok);
    }

    [Fact]
    public void Cancelling_promotes_the_first_waitlisted_member() => Assert.True(Scenarios.Cancel().Ok);
}

public class ReviewTests
{
    private static Review For(string id) => Delivery.Evaluate(Delivery.Teams.Single(t => t.Id == id));

    [Theory]
    [InlineData("reservations", "failure_rate")]
    [InlineData("payments", "lead_time")]
    [InlineData("scheduling", "span")]
    public void Worst_miss_comes_first(string team, string metric) => Assert.Equal(metric, For(team).Misses[0].Key);

    [Fact]
    public void Healthy_team_has_no_misses() => Assert.Empty(For("partners").Misses);

    [Fact]
    public void Templates_pass_their_own_check() =>
        Assert.All(Delivery.Teams.Select(Delivery.Evaluate), r => Assert.Null(Coach.Check(r, Coach.Template(r))));

    [Fact]
    public void Invented_number_is_rejected() =>
        Assert.Contains("63", Coach.Check(For("reservations"), new Draft("failure_rate", "It is 63 percent.", ["Why?"])));

    [Fact]
    public void Wrong_focus_is_rejected() =>
        Assert.NotNull(Coach.Check(For("reservations"), new Draft("restore", "Let us talk.", ["Why?"])));

    [Fact]
    public void Unusable_model_text_is_not_parsed()
    {
        Assert.Null(Coach.Parse("no json here"));
        Assert.Null(Coach.Parse("{\"focus\":\"x\"}"));
    }
}
