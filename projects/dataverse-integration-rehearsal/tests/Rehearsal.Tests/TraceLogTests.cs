using Rehearsal;

namespace Rehearsal.Tests;

public class TraceLogTests
{
    const string Head = "typename,messagename,primaryentity,mode,depth,correlationid,performanceexecutionduration\n";

    [Fact]
    public void Adds_the_synchronous_steps_of_each_save_and_leaves_nested_and_background_steps_out()
    {
        // Save c1: 200 + 100 (the depth 2 step ran inside the 200). Save c2: 400. Mean 350.
        var r = TraceLog.Read(Head +
            "Price,Create,salesorder,Synchronous,1,c1,200\n" +
            "\"Credit, limit\",Create,salesorder,0,1,c1,100\n" +
            "Totals,Update,salesorder,0,2,c1,150\n" +
            "Mail,Create,salesorder,Asynchronous,1,c1,5000\n" +
            "Price,Create,salesorder,0,1,c2,400\n" +
            "Price,Create,account,0,1,c3,9999\n", "salesorder");
        Assert.Equal((350d, 2, 1, 1), (r.MeanMs, r.Saves, r.NestedSkipped, r.AsyncSkipped));
        Assert.Contains(r.Steps, s => s.Step == "Credit, limit" && s.AverageMs == 100);
    }

    [Fact]
    public void Skips_bulk_saves_because_one_correlation_id_then_covers_many_rows()
    {
        var r = TraceLog.Read(Head + "P,Create,salesorder,0,1,c1,200\nP,Create,salesorder,0,1,c1,200\nP,Create,salesorder,0,1,c2,90\n", "salesorder");
        Assert.Equal((90d, 1, 1), (r.MeanMs, r.Saves, r.BulkSavesSkipped));
    }

    [Theory]
    [InlineData("", "empty")]
    [InlineData("typename,messagename\nA,B\n", "primaryentity")]
    [InlineData(Head + "P,Create,account,0,1,c1,5\n", "salesorder")]
    [InlineData(Head + "P,Create,salesorder,0,1,c1,fast\n", "line 2")]
    [InlineData(Head + "P,Create,salesorder,0,1,c1,-5\n", "line 2")]
    [InlineData(Head + "P,Create,salesorder,0,1,c1,NaN\n", "line 2")]
    public void Says_what_is_wrong_with_a_log_it_cannot_use(string csv, string says)
    {
        Assert.Contains(says, Assert.Throws<LogProblem>(() => TraceLog.Read(csv, "salesorder")).Message);
    }

    [Fact]
    public void Reads_the_display_names_of_an_exported_view()
    {
        var r = TraceLog.Read("Type Name;Message Name;Primary Entity;Mode;Depth;Correlation Id;Execution Duration\nP;Update;salesorder;Synchronous;1;c1;1,250\n", "salesorder");
        Assert.Equal(1250, r.MeanMs);
    }
}
