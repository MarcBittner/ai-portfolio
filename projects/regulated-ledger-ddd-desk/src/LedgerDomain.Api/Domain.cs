using System.Security.Cryptography;
using System.Text;

namespace LedgerDomain.Api;

public sealed class RuleViolation(string rule, string message) : Exception(message)
{
    public string Rule { get; } = rule;
}

public sealed record DomainEvent(string Context, string Aggregate, string Type, string Detail);

public sealed record Money
{
    public decimal Amount { get; }
    private Money(decimal amount) => Amount = amount;

    public static Money Of(decimal amount)
    {
        if (amount <= 0 || decimal.Round(amount, 2) != amount)
            throw new RuleViolation("MONEY-1", "An amount must be positive with at most two decimals.");
        return new Money(amount);
    }
}

public enum KycStatus { Pending, Verified, Rejected }

public abstract class AggregateRoot
{
    private readonly List<DomainEvent> _events = [];
    public IReadOnlyList<DomainEvent> TakeEvents()
    {
        var copy = _events.ToList();
        _events.Clear();
        return copy;
    }
    protected void Raise(string context, string aggregate, string type, string detail) =>
        _events.Add(new DomainEvent(context, aggregate, type, detail));
}

public sealed class Customer : AggregateRoot
{
    public string Id { get; }
    public string Name { get; }
    public KycStatus Kyc { get; private set; } = KycStatus.Pending;
    public string? VerifiedBy { get; private set; }

    public Customer(string id, string name)
    {
        Id = id;
        Name = name;
        Raise("Onboarding", id, "CustomerRegistered", name);
    }

    public void Verify(string officer)
    {
        if (Kyc != KycStatus.Pending)
            throw new RuleViolation("KYC-2", $"Customer is already {Kyc}; a KYC decision is final.");
        Kyc = KycStatus.Verified;
        VerifiedBy = officer;
        Raise("Onboarding", Id, "KycVerified", officer);
    }

    public void Reject(string officer)
    {
        if (Kyc != KycStatus.Pending)
            throw new RuleViolation("KYC-2", $"Customer is already {Kyc}; a KYC decision is final.");
        Kyc = KycStatus.Rejected;
        Raise("Onboarding", Id, "KycRejected", officer);
    }
}

public sealed class Account : AggregateRoot
{
    public const decimal StructuringFloor = 9000m;
    public const decimal ReportingThreshold = 10000m;
    public const int StructuringCount = 3;

    private readonly List<DateTimeOffset> _nearThreshold = [];
    public string Id { get; }
    public string CustomerId { get; }
    public decimal Balance { get; private set; }
    public bool Frozen { get; private set; }

    private Account(string id, string customerId)
    {
        Id = id;
        CustomerId = customerId;
    }

    public static Account Open(string id, Customer customer)
    {
        if (customer.Kyc != KycStatus.Verified)
            throw new RuleViolation("KYC-1", $"An account cannot be opened for a customer whose KYC is {customer.Kyc}.");
        var a = new Account(id, customer.Id);
        a.Raise("Accounts", id, "AccountOpened", customer.Id);
        return a;
    }

    public void EnsureCanReceive()
    {
        if (Frozen) throw new RuleViolation("ACC-1", $"Account {Id} is frozen.");
    }

    public void Deposit(Money amount, DateTimeOffset now)
    {
        EnsureCanReceive();
        Balance += amount.Amount;
        Raise("Accounts", Id, "Deposited", amount.Amount.ToString("0.00"));
        if (amount.Amount >= StructuringFloor && amount.Amount < ReportingThreshold)
        {
            _nearThreshold.RemoveAll(t => now - t > TimeSpan.FromHours(24));
            _nearThreshold.Add(now);
            if (_nearThreshold.Count >= StructuringCount)
            {
                Frozen = true;
                Raise("Compliance", Id, "SuspiciousActivityDetected",
                    $"{_nearThreshold.Count} deposits between {StructuringFloor:0} and {ReportingThreshold:0} within 24 hours; account frozen for review (AML-1).");
            }
        }
    }

    public void Withdraw(Money amount)
    {
        if (Frozen) throw new RuleViolation("ACC-1", $"Account {Id} is frozen.");
        if (Balance < amount.Amount)
            throw new RuleViolation("ACC-2", $"Insufficient funds: balance {Balance:0.00}, requested {amount.Amount:0.00}.");
        Balance -= amount.Amount;
        Raise("Accounts", Id, "Withdrawn", amount.Amount.ToString("0.00"));
    }
}

public enum TransferStatus { PendingApproval, Settled }

public sealed class Transfer : AggregateRoot
{
    public const decimal FourEyesAt = 10000m;
    public string Id { get; }
    public string From { get; }
    public string To { get; }
    public decimal Amount { get; }
    public string RequestedBy { get; }
    public string? ApprovedBy { get; private set; }
    public TransferStatus Status { get; private set; }

    public Transfer(string id, Account from, Account to, Money amount, string requestedBy)
    {
        if (from.Id == to.Id) throw new RuleViolation("TRF-1", "Source and destination must differ.");
        Id = id;
        From = from.Id;
        To = to.Id;
        Amount = amount.Amount;
        RequestedBy = requestedBy;
        Status = TransferStatus.PendingApproval;
        Raise("Payments", id, "TransferRequested", $"{from.Id} -> {to.Id} {Amount:0.00} by {requestedBy}");
    }

    public bool NeedsSecondApprover => Amount >= FourEyesAt;

    public void Settle(Account from, Account to, string? approver)
    {
        if (Status == TransferStatus.Settled) throw new RuleViolation("TRF-2", "Transfer is already settled.");
        if (NeedsSecondApprover)
        {
            if (approver is null) throw new RuleViolation("GOV-2", $"Transfers of {FourEyesAt:0} or more need a second approver.");
            if (string.Equals(approver, RequestedBy, StringComparison.OrdinalIgnoreCase))
                throw new RuleViolation("GOV-1", "The approver must be a different person from the requester (four-eyes).");
        }
        to.EnsureCanReceive();
        var money = Money.Of(Amount);
        from.Withdraw(money);
        to.Deposit(money, DateTimeOffset.UtcNow);
        ApprovedBy = approver;
        Status = TransferStatus.Settled;
        Raise("Payments", Id, "TransferSettled", approver is null ? "no second approver needed" : $"approved by {approver}");
    }
}

public sealed record AuditEntry(int Seq, DateTimeOffset At, string Context, string Aggregate, string Type, string Detail, string PrevHash, string Hash);

public sealed class AuditLog
{
    private readonly List<AuditEntry> _entries = [];
    public IReadOnlyList<AuditEntry> Entries => _entries;

    public static string Hash(int seq, string context, string aggregate, string type, string detail, string prev) =>
        Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes($"{seq}|{context}|{aggregate}|{type}|{detail}|{prev}"))).ToLowerInvariant();

    public void Append(DomainEvent e)
    {
        var prev = _entries.Count == 0 ? new string('0', 64) : _entries[^1].Hash;
        var seq = _entries.Count + 1;
        _entries.Add(new AuditEntry(seq, DateTimeOffset.UtcNow, e.Context, e.Aggregate, e.Type, e.Detail, prev,
            Hash(seq, e.Context, e.Aggregate, e.Type, e.Detail, prev)));
    }

    public int? FirstBrokenSeq()
    {
        var prev = new string('0', 64);
        foreach (var x in _entries)
        {
            if (x.PrevHash != prev || x.Hash != Hash(x.Seq, x.Context, x.Aggregate, x.Type, x.Detail, x.PrevHash)) return x.Seq;
            prev = x.Hash;
        }
        return null;
    }

    public void TamperForDemo()
    {
        if (_entries.Count == 0) return;
        var i = _entries.Count / 2;
        _entries[i] = _entries[i] with { Detail = _entries[i].Detail + " (edited after the fact)" };
    }
}
