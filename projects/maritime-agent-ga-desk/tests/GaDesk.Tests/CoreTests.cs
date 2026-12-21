using System.Text.Json;
using GaDesk;
using Xunit;

public class CoreTests
{
    static User U(string id) => Store.FindUser(id)!;

    [Fact]
    public void DeckhandCannotRunReports()
    {
        var r = Tools.Call(new Store(), U("ben"), "run_report", new() { ["kind"] = "overdue" });
        Assert.True(r.Denied);
        Assert.False(r.Ok);
    }

    [Fact]
    public void ProposalWritesNothingUntilApproved()
    {
        var s = new Store();
        var reply = new Agent(s).Run(U("ana"), "complete WO-1003", false);
        Assert.Equal("AP-1", reply.PendingApprovalId);
        Assert.Equal(WoStatus.Open, s.Orders.First(o => o.Id == "WO-1003").Status);
        var (outcome, _) = s.Decide("AP-1", U("cara"), true);
        Assert.Equal("ok", outcome);
        Assert.Equal(WoStatus.Done, s.Orders.First(o => o.Id == "WO-1003").Status);
    }

    [Fact]
    public void ApproverNeedsWritePermission()
    {
        var s = new Store();
        new Agent(s).Run(U("ana"), "complete WO-1003", false);
        var (outcome, _) = s.Decide("AP-1", U("ben"), true);
        Assert.Equal("denied", outcome);
        Assert.Equal("pending", s.Approvals[0].Status);
    }

    [Fact]
    public void RejectedProposalLeavesOrderOpen()
    {
        var s = new Store();
        new Agent(s).Run(U("ana"), "defer WO-1004 to 2027-01-10", false);
        s.Decide("AP-1", U("ana"), false);
        var wo = s.Orders.First(o => o.Id == "WO-1004");
        Assert.Equal(WoStatus.Open, wo.Status);
        Assert.Equal(new DateOnly(2026, 12, 23), wo.Due);
    }

    [Fact]
    public void DeferUsesTheGivenDate()
    {
        var s = new Store();
        new Agent(s).Run(U("ana"), "defer WO-1004 to 2027-01-10", false);
        s.Decide("AP-1", U("ana"), true);
        Assert.Equal(new DateOnly(2027, 1, 10), s.Orders.First(o => o.Id == "WO-1004").Due);
    }

    [Fact]
    public void OverdueReportListsOnlyOpenLateOrders()
    {
        var r = Tools.Call(new Store(), U("ana"), "run_report", new() { ["kind"] = "overdue" });
        Assert.StartsWith("3 overdue", r.Summary);
        Assert.DoesNotContain("WO-1007", r.Summary);
    }

    [Fact]
    public void RepeatedAskIsServedFromCacheAtZeroCost()
    {
        var s = new Store();
        var a = new Agent(s);
        var first = a.Run(U("ana"), "which work orders are overdue", false);
        var second = a.Run(U("ana"), "  Which work orders are OVERDUE ", false);
        Assert.False(first.CacheHit);
        Assert.True(second.CacheHit);
        Assert.Equal(0.0, second.CostUsd);
        Assert.True(first.CostUsd > 0);
    }

    [Fact]
    public void ApprovalInvalidatesTheCache()
    {
        var s = new Store();
        var a = new Agent(s);
        a.Run(U("ana"), "which work orders are overdue", false);
        a.Run(U("ana"), "complete WO-1001", false);
        s.Decide("AP-1", U("ana"), true);
        var after = a.Run(U("ana"), "which work orders are overdue", false);
        Assert.False(after.CacheHit);
        Assert.StartsWith("2 overdue", after.Answer);
    }

    [Fact]
    public void RouterPicksSmallLargeAndOffline()
    {
        var a = new Agent(new Store());
        Assert.Equal("small", a.Run(U("ana"), "which work orders are overdue", false).Model);
        Assert.Equal("large", a.Run(U("ana"), "show overdue and expiring", false).Model);
        var off = a.Run(U("ana"), "find the fire pump", true);
        Assert.Equal("vessel-local", off.Model);
        Assert.Equal(0.0, off.CostUsd);
    }

    [Fact]
    public void TrimmedContextIsSmallerThanAllTools()
    {
        var r = new Agent(new Store()).Run(U("ana"), "which work orders are overdue", false);
        Assert.True(r.TokensIn < r.TokensIfAllTools);
    }

    [Fact]
    public void McpListsToolsAndEnforcesPermissions()
    {
        var s = new Store();
        using var list = JsonDocument.Parse("""{"jsonrpc":"2.0","id":1,"method":"tools/list"}""");
        var res = JsonSerializer.Serialize(Mcp.Handle(s, U("ben"), list.RootElement));
        Assert.Contains("propose_work_order_update", res);
        using var call = JsonDocument.Parse("""{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"run_report","arguments":{"kind":"overdue"}}}""");
        var denied = JsonSerializer.Serialize(Mcp.Handle(s, U("ben"), call.RootElement));
        Assert.Contains("\"isError\":true", denied);
        var allowed = JsonSerializer.Serialize(Mcp.Handle(s, U("ana"), call.RootElement));
        Assert.Contains("\"isError\":false", allowed);
    }

    [Fact]
    public void McpUnknownMethodIsAnError()
    {
        using var bad = JsonDocument.Parse("""{"jsonrpc":"2.0","id":3,"method":"nope"}""");
        Assert.Contains("-32601", JsonSerializer.Serialize(Mcp.Handle(new Store(), U("ana"), bad.RootElement)));
    }

    [Fact]
    public void EveryEvalCasePasses()
    {
        var results = Evals.Run();
        Assert.Equal(Evals.Cases.Length, results.Count);
        Assert.All(results, r => Assert.True(r.Pass, $"{r.Name}: expected {r.Expected}, got {r.Actual}"));
    }

    [Fact]
    public void ReleasePlanFindsCriticalPathThroughOfflineModel()
    {
        var json = JsonSerializer.Serialize(Release.Plan(null, 1.0));
        Assert.Contains("\"criticalPath\":[\"T8\",\"T12\"]", json);
        Assert.Contains("\"gaDate\":\"2027-01-12\"", json);
        Assert.Contains("\"ready\":true", json);
    }

    [Fact]
    public void SlippingTheCriticalTicketPushesGaPastTheTarget()
    {
        var json = JsonSerializer.Serialize(Release.Plan("T8:10", 1.0));
        Assert.Contains("\"ready\":false", json);
        Assert.Contains("after the target", json);
    }

    [Fact]
    public void LowEvalPassRateBlocksGa()
    {
        Assert.Contains("\"ready\":false", JsonSerializer.Serialize(Release.Plan(null, 0.5)));
    }

    [Fact]
    public void SlipRejectsUnknownTicketsAndAbsurdDays()
    {
        Assert.Null(Release.ParseSlip("T99:3"));
        Assert.Null(Release.ParseSlip("T8:999"));
        Assert.Equal(3, Release.ParseSlip("T8:3")!.Value.Days);
    }

    [Fact]
    public void ResetRestoresSeedData()
    {
        var s = new Store();
        new Agent(s).Run(U("ana"), "complete WO-1001", false);
        s.Decide("AP-1", U("ana"), true);
        s.Reset();
        Assert.Equal(WoStatus.Open, s.Orders.First(o => o.Id == "WO-1001").Status);
        Assert.Empty(s.Approvals);
    }

    [Fact]
    public void GaGateStaysClosedUntilProductUxAndQaSignOff()
    {
        var store = new Store();
        Assert.Contains("waiting for sign-off: Product, UX, QA", JsonSerializer.Serialize(Release.Plan(null, 1.0, store.Signoffs)));
        foreach (var r in Store.SignoffRoles) Assert.Equal("ok", store.Sign(r, U("ana")).Outcome);
        Assert.Contains("\"ready\":true", JsonSerializer.Serialize(Release.Plan(null, 1.0, store.Signoffs)));
    }

    [Fact]
    public void DeckhandCannotSignOffTheRelease()
    {
        var store = new Store();
        Assert.Equal("denied", store.Sign("QA", U("ben")).Outcome);
        Assert.Empty(store.Signoffs);
        Assert.Contains("missing workorder.write", store.Audit.Last());
    }

    [Fact]
    public void AuditTrailSurvivesInPostgres()
    {
        var url = Environment.GetEnvironmentVariable("DATABASE_URL");
        if (string.IsNullOrEmpty(url)) return;
        var store = new Store { Ledger = new Ledger(url) };
        store.Reset();
        store.Propose("ana", "WO-1003", "complete", null);
        store.Sign("QA", U("ana"));
        var rows = new Ledger(url).Recent();
        Assert.Equal(2, rows.Count);
        Assert.Contains("proposed complete on WO-1003", rows[0]);
        Assert.Contains("signed off the release for QA", rows[1]);
    }
}
