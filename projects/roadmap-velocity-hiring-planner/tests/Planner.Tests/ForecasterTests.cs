using Planner.Domain;

namespace Planner.Tests;

public class ForecasterTests
{
    static Inputs Team(params RoadmapItem[] items) => new(
        [new(1, "A", "Mobile"), new(2, "B", "Web")],
        [.. new[] { "Mobile", "Web" }.SelectMany(s => Enumerable.Range(-5, 6).Select(i => new VelocitySample(s, i, i == -5 ? 4 : i == -4 ? 6 : 10, 1)))],
        [.. items]);

    static RoadmapItem Item(int id, int target, int mobile, bool promised = false) =>
        new(id, $"item {id}", "someone", target, promised, new() { ["Mobile"] = mobile });

    static Plan PlanFor(params int[] order) => new([.. order], [], [], []);

    [Fact]
    public void Velocity_uses_median_and_second_worst_of_six_sprints()
    {
        var (typical, slow) = Forecaster.Velocity(Team().Velocity, "Mobile");
        Assert.Equal(10, typical);
        Assert.Equal(6, slow);
    }

    [Fact]
    public void Work_is_taken_in_priority_order()
    {
        var inputs = Team(Item(1, 2, 20), Item(2, 2, 20));
        var first = Forecaster.Run(inputs, PlanFor(1, 2));
        var swapped = Forecaster.Run(inputs, PlanFor(2, 1));
        Assert.Equal(2, first.Items[0].TypicalSprint);
        Assert.Equal(4, first.Items[1].TypicalSprint);
        Assert.Equal(4, swapped.Items[0].TypicalSprint);
    }

    [Fact]
    public void Status_compares_normal_and_slow_pace_with_the_target()
    {
        var inputs = Team(Item(1, 2, 20));
        Assert.Equal("At risk", Forecaster.Run(inputs, PlanFor(1)).Items[0].Status);
        Assert.Equal("Will miss", Forecaster.Run(Team(Item(1, 1, 20)), PlanFor(1)).Items[0].Status);
        Assert.Equal("On track", Forecaster.Run(Team(Item(1, 4, 20)), PlanFor(1)).Items[0].Status);
    }

    [Fact]
    public void A_new_hire_ramps_and_a_moved_engineer_starts_at_half_speed()
    {
        var inputs = Team();
        var hired = new Plan([], [], [new(1, "Mobile", 4)], []);
        Assert.Equal(1, Forecaster.Strength(inputs, hired, "Mobile", 3));
        Assert.Equal(1.25, Forecaster.Strength(inputs, hired, "Mobile", 4));
        Assert.Equal(2, Forecaster.Strength(inputs, hired, "Mobile", 7));

        var moved = new Plan([], [], [], [new(2, "Mobile")]);
        Assert.Equal(1.5, Forecaster.Strength(inputs, moved, "Mobile", 1));
        Assert.Equal(0, Forecaster.Strength(inputs, moved, "Web", 1));
        Assert.Equal(2, Forecaster.Strength(inputs, moved, "Mobile", 4));
    }

    [Fact]
    public void Options_say_what_a_change_would_cost()
    {
        var inputs = Team(Item(1, 3, 30), Item(2, 3, 20, promised: true));
        var (about, options) = Planning.Options(inputs, PlanFor(1, 2));
        Assert.Equal("item 2", about);
        var first = options.Single(o => o.Change.Type == "top");
        Assert.Contains("item 2: at risk", first.Better[0]);
        Assert.Contains("item 1: will miss", first.Worse[0]);
    }

    [Fact]
    public void A_hire_cannot_start_before_recruiting_is_possible()
    {
        Assert.Throws<ArgumentException>(() => Planning.Apply(Team(), PlanFor(), new("hire", Stream: "Web", Sprint: 1)));
    }
}
