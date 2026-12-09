namespace OrderLedger.Api;

public sealed class MemoryStore : IOrderStore, IErpLedger
{
    sealed class OutboxRow
    {
        public string Status = "Pending";
        public int Attempts;
        public DateTimeOffset DueAt;
        public string? LastError;
        public string? ErpDocId;
    }

    sealed record OrderRow(long Id, string Key, string RequestHash, string CustomerRef, long Subtotal, long Tax, DateTimeOffset CreatedAt, List<OrderLineView> Lines);

    readonly object gate = new();
    readonly Dictionary<string, Product> products = new();
    readonly List<OrderRow> orders = [];
    readonly Dictionary<long, OutboxRow> outbox = [];
    readonly Dictionary<string, JournalEntry> journals = [];
    long nextOrder = 1;
    long nextDoc = 1;

    public MemoryStore() => SeedProducts();

    public string Kind => "memory";

    void SeedProducts()
    {
        products.Clear();
        foreach (var p in Catalog.Seed) products[p.Sku] = p;
    }

    public Task<IReadOnlyList<Product>> Products()
    {
        lock (gate) return Task.FromResult<IReadOnlyList<Product>>(products.Values.OrderBy(p => p.Sku, StringComparer.Ordinal).ToList());
    }

    public Task<PlaceResult> PlaceOrder(string idempotencyKey, PlaceOrderRequest request, DateTimeOffset now)
    {
        lock (gate)
        {
            var existing = orders.FirstOrDefault(o => o.Key == idempotencyKey);
            var hash = request.CustomerRef + "|" + string.Join(";", request.Lines.Select(l => l.Sku + ":" + l.Qty));
            if (existing is not null)
            {
                if (existing.RequestHash != hash)
                    throw new OrderRejectedException("idempotency_key_reuse", "This Idempotency-Key was already used with a different request");
                return Task.FromResult(new PlaceResult(View(existing), true));
            }

            if (request.Lines.Count == 0 || request.Lines.Any(l => l.Qty <= 0))
                throw new OrderRejectedException("invalid_lines", "An order needs at least one line with a positive quantity");
            foreach (var l in request.Lines)
                if (!products.ContainsKey(l.Sku)) throw new OrderRejectedException("unknown_sku", $"Unknown SKU {l.Sku}");
            foreach (var g in request.Lines.GroupBy(l => l.Sku))
                if (products[g.Key].Stock < g.Sum(l => l.Qty))
                    throw new OrderRejectedException("insufficient_stock", $"Not enough stock for {g.Key}");

            foreach (var g in request.Lines.GroupBy(l => l.Sku))
                products[g.Key] = products[g.Key] with { Stock = products[g.Key].Stock - g.Sum(l => l.Qty) };

            var lines = request.Lines.Select(l => new OrderLineView(l.Sku, l.Qty, products[l.Sku].PriceCents)).ToList();
            var subtotal = lines.Sum(l => l.Qty * l.UnitPriceCents);
            var row = new OrderRow(nextOrder++, idempotencyKey, hash, request.CustomerRef, subtotal, OrderMath.Tax(subtotal), now, lines);
            orders.Add(row);
            outbox[row.Id] = new OutboxRow { DueAt = now };
            return Task.FromResult(new PlaceResult(View(row), false));
        }
    }

    OrderView View(OrderRow o)
    {
        var b = outbox[o.Id];
        return new OrderView(o.Id, OrderMath.ExternalRef(o.Id), o.CustomerRef, o.Subtotal, o.Tax, o.Subtotal + o.Tax, o.CreatedAt,
            b.Status, b.Attempts, b.LastError, b.ErpDocId, o.Lines);
    }

    public Task<IReadOnlyList<OrderView>> Orders(int top)
    {
        lock (gate) return Task.FromResult<IReadOnlyList<OrderView>>(orders.OrderByDescending(o => o.Id).Take(top).Select(View).ToList());
    }

    public Task<int> OrderCount()
    {
        lock (gate) return Task.FromResult(orders.Count);
    }

    public Task<OrderView?> Order(long id)
    {
        lock (gate)
        {
            var o = orders.FirstOrDefault(o => o.Id == id);
            return Task.FromResult(o is null ? null : View(o));
        }
    }

    public Task<IReadOnlyList<OutboxItem>> ClaimDue(int batch, DateTimeOffset now, int lockSeconds)
    {
        lock (gate)
        {
            var due = orders
                .Where(o => outbox[o.Id] is { Status: "Pending" or "InFlight" } b && b.DueAt <= now)
                .OrderBy(o => outbox[o.Id].DueAt).ThenBy(o => o.Id)
                .Take(batch).ToList();
            var items = new List<OutboxItem>();
            foreach (var o in due)
            {
                var b = outbox[o.Id];
                b.Status = "InFlight";
                b.DueAt = now.AddSeconds(lockSeconds);
                items.Add(new OutboxItem(o.Id, OrderMath.ExternalRef(o.Id), o.CustomerRef, o.Subtotal, o.Tax, o.Subtotal + o.Tax, b.Attempts));
            }
            return Task.FromResult<IReadOnlyList<OutboxItem>>(items);
        }
    }

    public Task MarkPosted(long orderId, string erpDocId, DateTimeOffset now)
    {
        lock (gate)
        {
            var b = outbox[orderId];
            if (b.Status is not ("InFlight" or "Pending")) return Task.CompletedTask;
            b.Status = "Posted";
            b.ErpDocId = erpDocId;
            b.LastError = null;
        }
        return Task.CompletedTask;
    }

    public Task MarkFailed(long orderId, string error, DateTimeOffset nextAttemptAt, int maxAttempts, DateTimeOffset now)
    {
        lock (gate)
        {
            var b = outbox[orderId];
            if (b.Status is not ("InFlight" or "Pending")) return Task.CompletedTask;
            b.Attempts++;
            b.LastError = error.Length > 400 ? error[..400] : error;
            b.Status = b.Attempts >= maxAttempts ? "DeadLetter" : "Pending";
            b.DueAt = nextAttemptAt;
        }
        return Task.CompletedTask;
    }

    public Task<int> Requeue(long? orderId, DateTimeOffset now)
    {
        lock (gate)
        {
            var n = 0;
            foreach (var (id, b) in outbox)
            {
                if (orderId is { } want ? id != want : b.Status != "DeadLetter") continue;
                b.Status = "Pending";
                b.Attempts = 0;
                b.DueAt = now;
                b.ErpDocId = null;
                n++;
            }
            return Task.FromResult(n);
        }
    }

    public Task<OutboxSummary> Summary()
    {
        lock (gate)
        {
            int Count(string s) => outbox.Values.Count(b => b.Status == s);
            return Task.FromResult(new OutboxSummary(Count("Pending"), Count("InFlight"), Count("Posted"), Count("DeadLetter")));
        }
    }

    public Task<ReconciliationReport> Reconcile(DateTimeOffset now, int staleSeconds)
    {
        lock (gate)
        {
            var rows = orders.Select(o => (o.Id, o.Subtotal + o.Tax, outbox[o.Id].Status, o.CreatedAt)).ToList();
            return Task.FromResult(Reconciler.Compute(rows, journals.Values.ToList(), now, staleSeconds));
        }
    }

    public Task Reset()
    {
        lock (gate)
        {
            orders.Clear();
            outbox.Clear();
            journals.Clear();
            nextOrder = 1;
            nextDoc = 1;
            SeedProducts();
        }
        return Task.CompletedTask;
    }

    public Task<PostResult> PostJournal(string externalRef, long subtotalCents, long taxCents, DateTimeOffset now)
    {
        lock (gate)
        {
            if (subtotalCents < 0 || taxCents < 0) throw new ArgumentOutOfRangeException(nameof(subtotalCents), "Journal amounts must not be negative");
            if (journals.TryGetValue(externalRef, out var existing)) return Task.FromResult(new PostResult(existing.DocId, true));
            var doc = $"JE-{nextDoc++:D6}";
            journals[externalRef] = new JournalEntry(doc, externalRef, now, OrderMath.Journal(subtotalCents, taxCents));
            return Task.FromResult(new PostResult(doc, false));
        }
    }

    public Task<IReadOnlyList<JournalEntry>> Entries()
    {
        lock (gate) return Task.FromResult<IReadOnlyList<JournalEntry>>(journals.Values.OrderBy(j => j.DocId, StringComparer.Ordinal).ToList());
    }

    public Task Remove(string externalRef)
    {
        lock (gate) journals.Remove(externalRef);
        return Task.CompletedTask;
    }

    public Task Tamper(string externalRef, long deltaCents)
    {
        lock (gate)
        {
            if (!journals.TryGetValue(externalRef, out var j)) return Task.CompletedTask;
            var lines = j.Lines.Select(l => l.Account switch
            {
                Accounts.Receivable => l with { DebitCents = l.DebitCents + deltaCents },
                Accounts.Revenue => l with { CreditCents = l.CreditCents + deltaCents },
                _ => l,
            }).ToList();
            journals[externalRef] = j with { Lines = lines };
        }
        return Task.CompletedTask;
    }

}

public static class Catalog
{
    public static readonly Product[] Seed =
    [
        new("TRAIL-BOOT-42", "Trail boot, size 42", 12900, 40),
        new("SHELL-JKT-M", "Shell jacket, M", 18900, 25),
        new("MERINO-TEE-L", "Merino tee, L", 6500, 60),
        new("HEADLAMP-350", "Headlamp 350 lm", 3495, 8),
        new("WATER-BTL-1L", "Water bottle 1 L", 1850, 200),
    ];
}
