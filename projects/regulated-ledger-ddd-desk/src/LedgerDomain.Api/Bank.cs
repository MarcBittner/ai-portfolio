namespace LedgerDomain.Api;

public sealed record StepResult(string Step, bool Ok, string? Rule, string Message);

public sealed class Bank
{
    private readonly object _gate = new();
    private int _seq;
    public Dictionary<string, Customer> Customers { get; } = [];
    public Dictionary<string, Account> Accounts { get; } = [];
    public Dictionary<string, Transfer> Transfers { get; } = [];
    public AuditLog Audit { get; private set; } = new();

    private string NextId(string prefix) => $"{prefix}-{++_seq}";

    public T Run<T>(Func<T> work)
    {
        lock (_gate) return work();
    }

    private void Publish(AggregateRoot a)
    {
        foreach (var e in a.TakeEvents()) Audit.Append(e);
    }

    private void Refused(string aggregate, RuleViolation v) =>
        Audit.Append(new DomainEvent("Compliance", aggregate, "RuleRefused", $"{v.Rule}: {v.Message}"));

    private T Guard<T>(string aggregate, Func<T> work)
    {
        try { return work(); }
        catch (RuleViolation v) { Refused(aggregate, v); throw; }
    }

    private T Find<T>(Dictionary<string, T> set, string id, string kind) =>
        set.TryGetValue(id, out var x) ? x : throw new RuleViolation("NOTFOUND", $"{kind} {id} does not exist.");

    public Customer Register(string name) => Run(() =>
    {
        if (string.IsNullOrWhiteSpace(name)) throw new RuleViolation("CUST-1", "A customer needs a name.");
        var c = new Customer(NextId("cust"), name.Trim());
        Customers[c.Id] = c;
        Publish(c);
        return c;
    });

    public Customer Decide(string id, string officer, bool verify) => Run(() => Guard(id, () =>
    {
        var c = Find(Customers, id, "Customer");
        if (verify) c.Verify(officer); else c.Reject(officer);
        Publish(c);
        return c;
    }));

    public Account OpenAccount(string customerId) => Run(() => Guard(customerId, () =>
    {
        var a = Account.Open(NextId("acct"), Find(Customers, customerId, "Customer"));
        Accounts[a.Id] = a;
        Publish(a);
        return a;
    }));

    public Account Deposit(string id, decimal amount) => Run(() => Guard(id, () =>
    {
        var a = Find(Accounts, id, "Account");
        a.Deposit(Money.Of(amount), DateTimeOffset.UtcNow);
        Publish(a);
        return a;
    }));

    public Account Withdraw(string id, decimal amount) => Run(() => Guard(id, () =>
    {
        var a = Find(Accounts, id, "Account");
        a.Withdraw(Money.Of(amount));
        Publish(a);
        return a;
    }));

    public Transfer RequestTransfer(string from, string to, decimal amount, string by) => Run(() => Guard(from, () =>
    {
        var f = Find(Accounts, from, "Account");
        var t = Find(Accounts, to, "Account");
        var tr = new Transfer(NextId("trf"), f, t, Money.Of(amount), by);
        Transfers[tr.Id] = tr;
        Publish(tr);
        if (!tr.NeedsSecondApprover) Settle(tr, null);
        return tr;
    }));

    public Transfer Approve(string id, string approver) => Run(() => Guard(id, () =>
    {
        var tr = Find(Transfers, id, "Transfer");
        Settle(tr, approver);
        return tr;
    }));

    private void Settle(Transfer tr, string? approver)
    {
        var f = Accounts[tr.From];
        var t = Accounts[tr.To];
        tr.Settle(f, t, approver);
        Publish(tr);
        Publish(f);
        Publish(t);
    }

    public void Reset() => Run(() =>
    {
        Customers.Clear();
        Accounts.Clear();
        Transfers.Clear();
        Audit = new AuditLog();
        return 0;
    });

    private static StepResult Try(string label, Action a)
    {
        try { a(); return new StepResult(label, true, null, "accepted"); }
        catch (RuleViolation v) { return new StepResult(label, false, v.Rule, v.Message); }
    }

    public List<StepResult> Scenario(string name) => Run(() => ScenarioCore(name));

    private List<StepResult> ScenarioCore(string name)
    {
        Reset();
        var steps = new List<StepResult>();
        string cust = "", a1 = "", a2 = "";
        void Seed()
        {
            cust = Register("Harbor Credit Union member").Id;
            Decide(cust, "officer-ana", true);
            a1 = OpenAccount(cust).Id;
            a2 = OpenAccount(cust).Id;
            Deposit(a1, 50000);
        }
        switch (name)
        {
            case "kyc":
                var pending = Register("Unverified applicant").Id;
                steps.Add(Try("Open an account before KYC is verified", () => OpenAccount(pending)));
                steps.Add(Try("Verify the customer (officer-ana)", () => Decide(pending, "officer-ana", true)));
                steps.Add(Try("Open the account again", () => OpenAccount(pending)));
                steps.Add(Try("Change the KYC decision afterwards", () => Decide(pending, "officer-ben", false)));
                break;
            case "four-eyes":
                Seed();
                string trf = "";
                steps.Add(Try("Transfer 2,500.00 (below the four-eyes line)", () => RequestTransfer(a1, a2, 2500, "teller-cy")));
                steps.Add(Try("Request a transfer of 15,000.00 (waits for a second person)", () => trf = RequestTransfer(a1, a2, 15000, "teller-cy").Id));
                steps.Add(Try("Requester approves their own transfer", () => Approve(trf, "teller-cy")));
                steps.Add(Try("A different officer approves", () => Approve(trf, "officer-ana")));
                steps.Add(Try("Withdraw more than the balance", () => Withdraw(a1, 1_000_000)));
                break;
            case "structuring":
                Seed();
                for (var i = 1; i <= 3; i++)
                {
                    var n = i;
                    steps.Add(Try($"Deposit 9,500.00 (#{n} of the day)", () => Deposit(a2, 9500)));
                }
                steps.Add(Try("Withdraw from the now-frozen account", () => Withdraw(a2, 100)));
                break;
            case "tamper":
                Seed();
                Try("trade", () => RequestTransfer(a1, a2, 100, "teller-cy"));
                steps.Add(new StepResult("Verify the audit chain", Audit.FirstBrokenSeq() is null, null, "chain intact"));
                Audit.TamperForDemo();
                var broken = Audit.FirstBrokenSeq();
                steps.Add(new StepResult("Edit one old audit entry, then verify again", broken is null, broken is null ? null : "AUDIT-1",
                    broken is null ? "chain intact" : $"chain broken at entry {broken}"));
                break;
            default:
                throw new RuleViolation("NOTFOUND", $"No scenario {name}.");
        }
        return steps;
    }
}
