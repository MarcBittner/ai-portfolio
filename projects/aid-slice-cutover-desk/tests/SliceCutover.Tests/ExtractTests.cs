using SliceCutover.Domain;

namespace SliceCutover.Tests;

public class ExtractTests
{
    const string Columns = "credits SMALLINT, amount DECIMAL(7,2), note CHAR(10)";

    [Fact]
    public void Finds_each_kind_of_trouble_in_the_readers_own_rows()
    {
        var result = ExtractCheck.Run(Columns,
            "key,version,credits,amount,note\r\n1,1,12,100.00,ok\r\n2,1,12,100.00,\r\n3,1,12,100.00,\r\n4,5,12,90.00,\r\n",
            "key,version,credits,amount,note\n1,1,12,100,ok\n2,2,0,0,\"left, May\"\n3,2,7.5,62.50,\n4,5,12,100.00,\n5,1,3,25,\n");
        Assert.False(result.Open);
        Assert.Equal((5, 1), (result.Rows, result.InStep));
        Assert.Equal(["NotArrived", "DoesNotFit", "ChangedBehind", "NotArrived"], result.Findings.Select(f => f.State.ToString()));
        Assert.Equal(("amount", 390.00m, 287.50m), (result.MoneyColumn, result.OldTotal!.Value, result.NewTotal!.Value));
    }

    [Fact]
    public void Same_rows_mean_the_way_back_is_open()
        => Assert.True(ExtractCheck.Run("credits SMALLINT", "key,version,credits\nA,1,12", "version,key,credits\n1,A,12.0").Open);

    [Theory]
    [InlineData("", "key,version,credits\nA,1,2", "empty")]
    [InlineData("key,credits\nA,2", "key,version,credits\nA,1,2", "version")]
    [InlineData("key,version\nA,1", "key,version,credits\nA,1,2", "credits")]
    [InlineData("key,version,credits\nA,1", "key,version,credits\nA,1,2", "line 2")]
    [InlineData("key,version,credits\nA,1,2\nA,1,2", "key,version,credits\nA,1,2", "twice")]
    [InlineData("key,version,credits\nA,x,2", "key,version,credits\nA,1,2", "whole number")]
    [InlineData("key,version,credits\n\"A,1,2", "key,version,credits\nA,1,2", "never closes")]
    [InlineData("key,version,credits\n,1,2", "key,version,credits\nA,1,2", "blank")]
    public void Says_what_is_wrong_with_the_input(string old, string @new, string expected)
        => Assert.Contains(expected, Assert.Throws<InputError>(() => ExtractCheck.Run("credits SMALLINT", old, @new)).Message);

    [Fact]
    public void Numbers_that_are_no_numbers_do_not_break_the_totals()
    {
        var result = ExtractCheck.Run("amount DECIMAL(7,2)", "key,version,amount\nA,1,n/a", "key,version,amount\nA,2,79228162514264337593543950335");
        Assert.Null(result.OldTotal);
        Assert.Null(result.NewTotal);
        Assert.Equal(RowState.DoesNotFit, result.Findings.Single().State);
    }
}
