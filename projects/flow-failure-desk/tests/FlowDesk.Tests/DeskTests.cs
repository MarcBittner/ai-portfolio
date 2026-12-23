using FlowDesk;
using Xunit;

public class DeskTests
{
    public static IEnumerable<object[]> Ids() => Cases.All.Select(c => new object[] { c.Id });

    [Theory, MemberData(nameof(Ids))]
    public void EveryCaseFailsAsReportedAndPassesWithTheFix(string id)
    {
        var c = Cases.Find(id)!;
        var before = Desk.Replay(c, fix: false);
        Assert.Equal(c.Runs.Length, before.Failed);
        var after = Desk.Replay(c, fix: true);
        Assert.Equal(c.Runs.Length, after.Succeeded);
        Assert.Equal(0, after.Duplicates);
    }

    [Theory, MemberData(nameof(Ids))]
    public void PromotionIsRefusedWithoutTheFixAndAllowedWithIt(string id)
    {
        var c = Cases.Find(id)!;
        Assert.False(Desk.Promote(c, fix: false).Promoted);
        Assert.True(Desk.Promote(c, fix: true).Promoted);
    }

    [Fact]
    public void RetryAloneStillDuplicatesTheInvoiceRows()
    {
        var c = Cases.Find("invoice")!;
        var flow = c.Fixed().Definition;
        flow["actions"]!["Record_invoice"]!["inputs"]!["host"]!["operationId"] = "CreateRecord";
        Assert.Equal(c.Runs.Length, c.Runs.Sum(r => Runner.Run(flow, c.Environment, r).Duplicates));
    }

    [Fact]
    public void ApplyingAFixLeavesTheProductionCopyAlone()
    {
        var c = Cases.Find("visit")!;
        c.Fixed();
        Assert.DoesNotContain("prvCreatecf_sitevisit", c.Environment.RolePrivileges);
    }

    [Fact]
    public void DiffShowsOnlyTheChangedColumn()
    {
        var changed = Desk.Open(Cases.Find("vendor")!).Diff.Where(l => l.Mark != " ").ToList();
        Assert.Contains(changed, l => l.Mark == "-" && l.Text.Contains("VendorTaxID"));
        Assert.Contains(changed, l => l.Mark == "+" && l.Text.Contains("TaxRegistrationNo"));
        Assert.Equal(2, changed.Count);
    }

    [Fact]
    public void TheAgentGetsAReplyForAnUnknownOrder()
    {
        var run = Desk.Replay(Cases.Find("agent")!, fix: true).Runs[0];
        Assert.Contains(run.Steps, s => s.Detail.Contains("I could not find order BW-1057"));
    }
}
