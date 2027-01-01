using FeeChange.Desk;

namespace FeeChange.Tests;

public sealed class PlanTests
{
    [Fact]
    public void Work_skips_weekends()
    {
        Assert.Equal(new DateOnly(2027, 1, 11), Calendar.Next(new DateOnly(2027, 1, 8)));
    }

    [Theory]
    [InlineData(2027, 1, 26, false)]
    [InlineData(2027, 1, 27, true)] // last three working days of January
    [InlineData(2027, 1, 29, true)]
    [InlineData(2027, 2, 1, true)] // first working day of February
    [InlineData(2027, 2, 2, false)]
    public void Month_end_freeze(int y, int m, int d, bool frozen) =>
        Assert.Equal(frozen, Calendar.Frozen(new DateOnly(y, m, d)));

    [Fact]
    public void A_release_waits_for_the_freeze_to_end_and_other_work_does_not()
    {
        var steps = Calendar.Schedule(new DateOnly(2027, 1, 26),
        [
            new("a", "build", "Developer", 1, "", []),
            new("b", "release", "Operations", 1, "", ["a"], Release: true),
            new("c", "test", "Tester", 1, "", ["a"]),
        ]);
        Assert.Equal(new DateOnly(2027, 2, 2), steps[1].Start);
        Assert.Equal(new DateOnly(2027, 1, 28), steps[2].Start);
    }

    [Fact]
    public async Task A_changed_choice_moves_the_dates()
    {
        var today = new DateOnly(2027, 1, 1);
        var small = await Bench.Plan(Db.Open(), Changes.Find("age")!, "corrected", today);
        var large = await Bench.Plan(Db.Open(), Changes.Find("number")!, "corrected", today);
        Assert.True(large.Done > small.Done);
        Assert.All(small.Steps.Concat(large.Steps), s => Assert.DoesNotContain(s.Start.DayOfWeek, new[] { DayOfWeek.Saturday, DayOfWeek.Sunday }));
        Assert.All(large.Steps.Where(s => s.Release), s => Assert.False(Calendar.Frozen(s.Start)));
    }

    [Fact]
    public async Task Only_widening_by_a_second_column_plans_the_move_and_then_the_removal()
    {
        var plan = await Bench.Plan(Db.Open(), Changes.Find("number")!, "corrected", new DateOnly(2027, 1, 1));
        var release = plan.Steps.Single(s => s.Id == "release");
        var move = plan.Steps.Single(s => s.Id == "move");
        var remove = plan.Steps.Single(s => s.Id == "remove");
        Assert.True(move.Start > release.End && remove.Start > move.End);
        Assert.True(remove.Release && !Calendar.Frozen(remove.Start));
        Assert.Equal(5, move.Days);
        var other = await Bench.Plan(Db.Open(), Changes.Find("reason")!, "corrected", new DateOnly(2027, 1, 1));
        Assert.DoesNotContain(other.Steps, s => s.Id is "move" or "remove");
    }

    [Fact]
    public async Task The_reader_is_released_before_the_writer_when_the_check_says_so()
    {
        var plan = await Bench.Plan(Db.Open(), Changes.Find("reason")!, "corrected", new DateOnly(2027, 1, 1));
        var loader = plan.Steps.Single(s => s.Id == "loader-release");
        var rest = plan.Steps.Single(s => s.Id == "release");
        Assert.True(loader.End < rest.Start);
        Assert.All(plan.Steps, s => Assert.NotEmpty(s.How));
    }
}
