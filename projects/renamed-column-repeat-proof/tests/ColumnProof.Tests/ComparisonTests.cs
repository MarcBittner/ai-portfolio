using ColumnProof;
using static ColumnProof.Tests.Make;

namespace ColumnProof.Tests;

public class ComparisonTests
{
    [Fact]
    public void Only_rows_in_which_the_candidates_differ_are_counted()
    {
        var day = DayField(File(60, ("A", i => i), ("B", i => i < 25 ? i + 3 : i)));
        Assert.Equal(25, day.Telling);
        Assert.Equal((25, 25), (day.Candidates.Single(c => c.Column == "A").SameTelling, day.Candidates.Single(c => c.Column == "A").Telling));
        Assert.Equal((35, 60), (day.Candidates.Single(c => c.Column == "B").Same, day.Candidates.Single(c => c.Column == "B").Repeated));
        Assert.Equal("A", day.Chosen);
    }

    [Fact]
    public void A_corrected_result_is_never_counted_against_a_column()
    {
        var file = File(40, i => i < 10 ? "C" : "F", ("A", i => i < 10 ? i - 1 : i), ("B", i => i + 3));
        var check = Comparison.Check(Config, Records(100), file);
        var day = check.Fields.Single(f => f.Field == "day");
        Assert.Equal(10, check.Corrected);
        Assert.Equal((30, 30), (day.Candidates.Single(c => c.Column == "A").SameTelling, day.Telling));
        Assert.Equal("A", day.Chosen);
    }

    [Theory]
    [InlineData(19, Outcome.CannotSettle)]
    [InlineData(20, Outcome.Moved)]
    public void Twenty_telling_rows_can_settle_it_and_nineteen_cannot(int telling, Outcome expected)
    {
        var day = DayField(File(60, ("A", i => i), ("B", i => i < telling ? i + 3 : i)));
        Assert.Equal(expected, day.Outcome);
        Assert.Equal(expected == Outcome.Moved ? "A" : null, day.Chosen);
    }

    [Theory]
    [InlineData(5, Outcome.Moved)]
    [InlineData(6, Outcome.Contradicted)]
    public void Ninety_five_in_a_hundred_holds_and_just_under_does_not(int wrong, Outcome expected) =>
        Assert.Equal(expected, DayField(File(100, ("A", i => i < wrong ? i + 1 : i))).Outcome);

    [Fact]
    public void Two_columns_that_both_agree_are_held()
    {
        var day = DayField(File(60, ("A", i => i), ("B", i => i), ("D", i => i + 2)));
        Assert.Equal(Outcome.Ambiguous, day.Outcome);
        Assert.Null(day.Chosen);
    }

    [Fact]
    public void A_meaning_changed_under_the_same_name_is_stopped()
    {
        var check = Comparison.Check(Config, Records(100), File(60, ("DAY", i => i + 2)));
        Assert.True(check.Held);
        Assert.Equal(Outcome.Contradicted, check.Fields.Single().Outcome);
    }

    [Fact]
    public void A_file_with_an_extra_column_loads() =>
        Assert.False(Comparison.Check(Config, Records(100), File(60, ("DAY", i => i), ("EXTRA", i => i + 9))).Held);

    [Fact]
    public void New_record_numbers_are_held_and_nothing_is_matched_on_anything_else()
    {
        var file = File(60, ("DAY", i => i));
        foreach (var row in file.Rows) row["ID"] = "N" + row["ID"];
        var check = Comparison.Check(Config, Records(100), file);
        Assert.True(check.Held);
        Assert.Equal(0, check.Repeated);
        Assert.Equal(Outcome.CannotSettle, check.Fields.Single().Outcome);
    }
}
