using ParamCheck;
using Xunit;

public class Tests
{
    [Fact]
    public void Applying_every_proposed_fix_leaves_only_the_room_a_person_must_name()
    {
        var model = Model.Read(Sample.Csv());
        var before = Rules.Check(model);
        Assert.Equal(Rules.All.Select(r => r.Id).Order(), before.Findings.Select(f => f.Rule).Distinct().Order());

        var outcomes = model.Apply(before.Findings.Where(f => f.Fix is not null).Select(f => f.Fix!));

        Assert.All(outcomes, o => Assert.Equal("applied", o.Result));
        Assert.Equal("room-data", Assert.Single(Rules.Check(model).Findings).Rule);
    }

    [Fact]
    public void A_value_edited_after_the_export_is_not_overwritten()
    {
        var model = Model.Read("ElementId,Category,Mark\n1,Doors,D-7\n");
        var outcome = Assert.Single(model.Apply([new Change(1, "Mark", "D-1", "D-2")]));
        Assert.Equal("skipped: value changed", outcome.Result);
        Assert.Contains("D-7", model.Write());
    }

    [Fact]
    public void A_tab_export_with_quoted_text_reads_and_the_change_list_reads_back()
    {
        var model = Model.Read("\uFEFFElementId\tCategory\tMark\r\n1\tDoors\t\"D \"\"A\"\", 1\"\r\n2\tDoors\t\"D \"\"A\"\", 1\"\r\n");
        var fix = Assert.Single(Rules.Check(model, ["duplicate-mark"]).Findings).Fix!;
        Assert.Equal(fix, Assert.Single(Changes.Read(Changes.Write([fix]))));
    }

    [Fact]
    public void A_missing_column_is_reported_not_passed()
    {
        var result = Rules.Check(Model.Read("ElementId,Category\n1,Doors\n"));
        Assert.Empty(result.Findings);
        Assert.Equal(Rules.All.Length, result.NotRun.Count);
    }

    [Theory]
    [InlineData("")]
    [InlineData("Id,Category\n1,Doors\n")]
    [InlineData("ElementId,Category\nx,Doors\n")]
    [InlineData("ElementId,Category\n1,Doors\n1,Doors\n")]
    public void A_broken_export_is_refused(string csv) => Assert.Throws<FormatException>(() => Model.Read(csv));
}
