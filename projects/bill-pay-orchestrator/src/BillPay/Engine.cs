namespace BillPay;

/// <summary>One pipeline for every product: risk, routing, submission, posting. Products differ only in configuration.</summary>
public sealed class Engine
{
    private readonly object _gate = new();
    private readonly Dictionary<string, Payment> _byBill = [];
    private int _next;

    public List<Product> Products { get; } =
    [
        new("bill-pay", "Supplier bill pay", 40, 80, ["NZ", "AU", "US", "GB"], ["bank", "card"]),
        new("payroll", "Payroll run", 25, 65, ["NZ", "AU", "GB"], ["bank"]),
    ];

    public List<Provider> Providers { get; } =
    [
        new("Kestrel", ["NZ", "AU"], ["bank"], 0.20m),
        new("Harrier", ["NZ", "AU", "US", "GB"], ["bank", "card"], 0.45m),
        new("Osprey", ["US", "GB"], ["bank"], 0.30m),
    ];

    public List<Bill> Bills { get; } =
    [
        new("B-101", "Tui Flour Mills", "NZ", "NZD", 1840.50m, "INV-7781", "Fri", false, false, 1700m),
        new("B-102", "Coastline Packaging", "AU", "AUD", 612.00m, "CP-2290", "Fri", false, false, 640m),
        new("B-103", "Northgate Ovens", "GB", "GBP", 9450.00m, "NG-0032", "Mon", false, true, 2100m),
        new("B-104", "Prairie Yeast Co", "US", "USD", 388.25m, "PY-5510", "Tue", true, false, 0m),
        new("B-105", "Tui Flour Mills", "NZ", "NZD", 1840.50m, "INV-7781-COPY", "Fri", false, false, 1700m),
    ];

    public Ledger Ledger { get; } = new();

    public T Read<T>(Func<IReadOnlyCollection<Payment>, T> read)
    {
        lock (_gate) return read(_byBill.Values);
    }

    public Product? AddProduct(string name, string[] markets, int reviewAt, int blockAt)
    {
        lock (_gate)
        {
            if (Products.Count >= 6) return null;
            var product = new Product($"custom-{Products.Count}", name, reviewAt, blockAt, markets, ["bank", "card"]);
            Products.Add(product);
            return product;
        }
    }

    public string? Validate(Bill bill, Product product, string rail) =>
        bill.Amount <= 0 || decimal.Round(bill.Amount, 2) != bill.Amount ? "Amount must be positive with at most two decimals." :
        !product.Markets.Contains(bill.Market) ? $"{product.Name} is not offered in {bill.Market}." :
        !product.Rails.Contains(rail) ? $"{product.Name} does not allow {rail} payments." : null;

    /// <summary>The bill id is the idempotency key: a repeat returns the first payment and sends nothing.</summary>
    public PayResult Pay(Bill bill, string productId, string rail, bool approved = false)
    {
        lock (_gate)
        {
            var product = Products.First(p => p.Id == productId);
            if (_byBill.TryGetValue(bill.Id, out var existing)
                && !(existing.Status == Status.Held && approved)
                && existing.Status is not (Status.Failed or Status.Rejected))
                return new(existing, true);

            approved = approved && existing?.Status == Status.Held;

            var payment = new Payment
            {
                Id = existing?.Id ?? $"P-{++_next:D5}",
                BillId = bill.Id, Product = productId, Supplier = bill.Supplier,
                Currency = bill.Currency, Amount = bill.Amount, Market = bill.Market,
            };

            if (Validate(bill, product, rail) is { } error)
            {
                payment.Status = Status.Rejected;
                payment.Steps.Add(new("Validate", "rejected", error));
                _byBill[bill.Id] = payment;
                return new(payment, false);
            }
            payment.Steps.Add(new("Validate", "ok", $"{product.Name}, {bill.Market}, {rail}"));

            payment.Signals.AddRange(Risk.Score(bill, _byBill.Values));
            payment.RiskScore = Math.Min(100, payment.Signals.Sum(s => s.Points));
            var limits = $"score {payment.RiskScore}; review at {product.ReviewAt}, block at {product.BlockAt}";
            _byBill[bill.Id] = payment;
            if (payment.RiskScore >= product.BlockAt)
            {
                payment.Status = Status.Blocked;
                payment.Steps.Add(new("Risk", "blocked", limits));
                return new(payment, false);
            }
            if (payment.RiskScore >= product.ReviewAt && !approved)
            {
                payment.Status = Status.Held;
                payment.Steps.Add(new("Risk", "held", limits));
                return new(payment, false);
            }
            payment.Steps.Add(new("Risk", approved ? "approved by a person" : "ok", limits));

            Submit(payment, rail);
            return new(payment, false);
        }
    }

    private void Submit(Payment payment, string rail)
    {
        var route = Providers
            .Where(p => p.Markets.Contains(payment.Market) && p.Rails.Contains(rail))
            .OrderBy(p => p.Fee);

        foreach (var provider in route)
        {
            // Half-open: every 10th payment probes an open circuit so a recovered provider comes back.
            if (provider.CircuitOpen && ++provider.SkippedWhileOpen % 10 != 0)
            {
                payment.Steps.Add(new("Route", "skipped", $"{provider.Name}: circuit open after repeated failures"));
                continue;
            }
            var (outcome, reference) = provider.Send(payment.Id);
            switch (outcome)
            {
                case SendOutcome.Unavailable:
                    provider.Failures++;
                    payment.Steps.Add(new("Submit", "unavailable", $"{provider.Name} refused the request; trying the next provider"));
                    continue;
                case SendOutcome.NoReply:
                    provider.Failures++;
                    payment.Provider = provider.Name;
                    payment.Fee = provider.Fee;
                    payment.Status = Status.Unconfirmed;
                    payment.Steps.Add(new("Submit", "no reply", $"{provider.Name} may hold the money. Not sent elsewhere; check status first."));
                    return;
                default:
                    provider.Failures = 0;
                    payment.Provider = provider.Name;
                    payment.Fee = provider.Fee;
                    payment.Steps.Add(new("Submit", "accepted", $"{provider.Name}, reference {reference}"));
                    Settle(payment, reference!);
                    return;
            }
        }
        payment.Status = Status.Failed;
        payment.Steps.Add(new("Submit", "failed", "No provider could take this payment. Nothing moved; it is safe to retry."));
    }

    private void Settle(Payment payment, string reference)
    {
        payment.ProviderRef = reference;
        payment.Status = Status.Paid;
        Ledger.Post(payment.Id, "payment", payment.Currency,
            new("Accounts payable", payment.Amount, 0),
            new("Payment fees", payment.Fee, 0),
            new("Bank", 0, payment.Amount + payment.Fee));
        payment.Steps.Add(new("Ledger", "posted", $"Bill {payment.BillId} marked paid; debits equal credits"));
    }

    public Payment? CheckStatus(string paymentId)
    {
        lock (_gate)
        {
            var payment = _byBill.Values.FirstOrDefault(p => p.Id == paymentId);
            if (payment is not { Status: Status.Unconfirmed }) return payment;
            var reference = Providers.First(p => p.Name == payment.Provider).Lookup(payment.Id);
            if (reference is null) return payment;
            payment.Steps.Add(new("Status check", "confirmed", $"{payment.Provider} has it, reference {reference}"));
            Settle(payment, reference);
            return payment;
        }
    }

    public void SetHealth(string name, Health health)
    {
        lock (_gate)
        {
            var provider = Providers.First(p => p.Name == name);
            provider.Health = health;
            if (health == Health.Up) provider.Failures = provider.SkippedWhileOpen = 0;
        }
    }

    public object Reconcile()
    {
        lock (_gate)
        {
            var paid = _byBill.Values.Count(p => p.Status == Status.Paid);
            var unconfirmed = _byBill.Values.Count(p => p.Status == Status.Unconfirmed);
            var moved = Providers.Sum(p => p.MoneyMovements);
            return new
            {
                paid, unconfirmed,
                providerMovements = moved,
                ledgerEntries = Ledger.Entries.Count,
                matches = moved == paid + unconfirmed && Ledger.Entries.Count == paid && Ledger.Balanced,
            };
        }
    }
}
