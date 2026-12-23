namespace FundAllocation;

public sealed class Refused(string message, int status = StatusCodes.Status409Conflict) : Exception(message)
{
    public int Status { get; } = status;
}

/// One shared workspace. Every public method holds the lock.
public sealed class Desk : IDisposable
{
    readonly object gate = new();
    readonly string path;
    FundData fund = Sample.Data();
    Dictionary<string, Decision> decisions = [];
    Store store;

    public Desk(string path)
    {
        this.path = path;
        File.Delete(path);
        store = new Store(path);
    }

    public object State()
    {
        lock (gate)
        {
            var rules = Parity.Apply(decisions);
            return new
            {
                Sample.Fund,
                fund.Investors,
                Calls = fund.Calls.Select(c => new { c.Id, c.Name, c.Deal, c.Excused, Run = Engine.Calculate(fund, c, rules) }),
                Parity.Causes,
                Differences = Parity.Compare(fund),
                Decisions = decisions.Values,
                Gate = Parity.Check(fund, decisions),
                Records = store.All().Select(r => new { r.Id, r.CallId, r.Total, r.PostedAt, r.Hash }),
            };
        }
    }

    public void Decide(string cause, bool adopt, string? reason)
    {
        lock (gate)
        {
            if (Parity.Causes.All(c => c.Id != cause)) throw new Refused("Unknown cause.", 422);
            if (string.IsNullOrWhiteSpace(reason) || reason.Trim().Length < 10 || reason.Length > 300)
                throw new Refused("Write a reason of 10 to 300 characters. It is the record an auditor reads.", 422);
            decisions[cause] = new(cause, adopt, reason.Trim());
        }
    }

    public void Post(string callId)
    {
        lock (gate)
        {
            var call = fund.Calls.FirstOrDefault(c => c.Id == callId) ?? throw new Refused("Unknown call.", 422);
            if (!Parity.Check(fund, decisions).Open)
                throw new Refused("The new service is not cleared yet. Finish the decisions on the Old vs new tab.");
            if (store.All().Any(r => r.CallId == callId)) throw new Refused($"{call.Name} is already posted.");
            var rules = Parity.Apply(decisions);
            store.Post(new(fund, call.Id, rules, Engine.Calculate(fund, call, rules).Lines), DateTimeOffset.UtcNow);
        }
    }

    public object Replay(long id)
    {
        lock (gate)
        {
            var record = Find(id);
            var snap = record.Snapshot;
            var call = snap.Fund.Calls.Single(c => c.Id == snap.CallId);
            var replayed = Engine.Calculate(snap.Fund, call, snap.Rules);
            var today = Engine.Calculate(fund, fund.Calls.Single(c => c.Id == snap.CallId), Parity.Apply(decisions));
            var changed = snap.Lines.Select((l, n) => new { l.InvestorId, Posted = l.Total, Today = today.Lines[n].Total })
                .Where(x => x.Posted != x.Today).ToArray();
            return new
            {
                Matches = replayed.Lines.Select(l => l.Total).SequenceEqual(snap.Lines.Select(l => l.Total)),
                HashIntact = Store.Verify(record),
                Changed = changed,
            };
        }
    }

    public string Overwrite(long id)
    {
        lock (gate) return store.TryOverwrite(Find(id).Id);
    }

    public void SetCommitment(string investorId, decimal amount)
    {
        lock (gate)
        {
            if (amount is < 1_000_000m or > 500_000_000m) throw new Refused("Commitment must be between 1,000,000 and 500,000,000.", 422);
            if (fund.Investors.All(i => i.Id != investorId)) throw new Refused("Unknown investor.", 422);
            fund = fund with { Investors = [.. fund.Investors.Select(i => i.Id == investorId ? i with { Commitment = amount } : i)] };
        }
    }

    public void Reset()
    {
        lock (gate)
        {
            store.Dispose();
            File.Delete(path);
            store = new Store(path);
            fund = Sample.Data();
            decisions = [];
        }
    }

    PostedRecord Find(long id) => store.All().FirstOrDefault(r => r.Id == id) ?? throw new Refused("No such posted run.", 422);

    public void Dispose() => store.Dispose();
}
