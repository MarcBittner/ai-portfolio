using LedgerDomain.Api;
using Xunit;

public class DomainTests
{
    private static (Bank bank, string a1, string a2) Seeded()
    {
        var b = new Bank();
        var c = b.Register("Test member").Id;
        b.Decide(c, "officer-ana", true);
        var a1 = b.OpenAccount(c).Id;
        var a2 = b.OpenAccount(c).Id;
        b.Deposit(a1, 50000);
        return (b, a1, a2);
    }

    [Fact]
    public void AccountNeedsVerifiedKyc()
    {
        var b = new Bank();
        var c = b.Register("Pending").Id;
        Assert.Equal("KYC-1", Assert.Throws<RuleViolation>(() => b.OpenAccount(c)).Rule);
    }

    [Fact]
    public void KycDecisionIsFinal()
    {
        var b = new Bank();
        var c = b.Register("Member").Id;
        b.Decide(c, "o1", true);
        Assert.Equal("KYC-2", Assert.Throws<RuleViolation>(() => b.Decide(c, "o2", false)).Rule);
    }

    [Fact]
    public void LargeTransferNeedsADifferentApprover()
    {
        var (b, a1, a2) = Seeded();
        var t = b.RequestTransfer(a1, a2, 15000, "teller");
        Assert.Equal(TransferStatus.PendingApproval, t.Status);
        Assert.Equal("GOV-1", Assert.Throws<RuleViolation>(() => b.Approve(t.Id, "teller")).Rule);
        b.Approve(t.Id, "officer");
        Assert.Equal(TransferStatus.Settled, t.Status);
        Assert.Equal(35000m, b.Accounts[a1].Balance);
        Assert.Equal(15000m, b.Accounts[a2].Balance);
    }

    [Fact]
    public void SmallTransferSettlesAtOnce()
    {
        var (b, a1, a2) = Seeded();
        Assert.Equal(TransferStatus.Settled, b.RequestTransfer(a1, a2, 2500, "teller").Status);
    }

    [Fact]
    public void ThreeNearThresholdDepositsFreezeTheAccount()
    {
        var (b, _, a2) = Seeded();
        for (var i = 0; i < 3; i++) b.Deposit(a2, 9500);
        Assert.True(b.Accounts[a2].Frozen);
        Assert.Equal("ACC-1", Assert.Throws<RuleViolation>(() => b.Withdraw(a2, 1)).Rule);
    }

    [Fact]
    public void OverdraftIsRefusedAndRefusalIsAudited()
    {
        var (b, a1, _) = Seeded();
        Assert.Equal("ACC-2", Assert.Throws<RuleViolation>(() => b.Withdraw(a1, 1_000_000)).Rule);
        Assert.Contains(b.Audit.Entries, e => e.Type == "RuleRefused" && e.Detail.StartsWith("ACC-2"));
    }

    [Fact]
    public void MoneyRejectsZeroAndFractions()
    {
        Assert.Throws<RuleViolation>(() => Money.Of(0));
        Assert.Throws<RuleViolation>(() => Money.Of(1.005m));
    }

    [Fact]
    public void EditingHistoryBreaksTheAuditChain()
    {
        var (b, _, _) = Seeded();
        Assert.Null(b.Audit.FirstBrokenSeq());
        b.Audit.TamperForDemo();
        Assert.NotNull(b.Audit.FirstBrokenSeq());
    }

    [Theory]
    [InlineData("kyc")]
    [InlineData("four-eyes")]
    [InlineData("structuring")]
    [InlineData("tamper")]
    public void EveryScenarioRuns(string name) => Assert.NotEmpty(new Bank().Scenario(name));
}
