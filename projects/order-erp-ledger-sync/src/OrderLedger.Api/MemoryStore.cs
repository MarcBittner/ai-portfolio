namespace OrderLedger.Api;

/// <summary>In-process equivalent of <see cref="SqlStore"/>; both pass the same contract tests.</summary>
public sealed class MemoryStore(int orderCap = MemoryStore.DefaultOrderCap) : IOrderStore, IErpLedger, IErpSandbox
{
    public const int DefaultOrderCap = 400;

    sealed class OutboxRow
    {
        public string Status = SyncStatus.Pending;
        public int Attempts;
        public DateTimeOffset DueAt;
        public string? LastError;
        public string? ErpDocId;
    }

    sealed record OrderRow(long Id, string Key, string RequestHash, string CustomerRef, long Subtotal, long Tax, DateTimeOffset CreatedAt, List<OrderLineView> Lines);

    readonly object gate = new();
    readonly Dictionary<string, Product> products = SeedProducts();
    readonly SortedDictionary<long, OrderRow> orders = [];
    readonly Dictionary<string, OrderRow> ordersByKey = new(StringComparer.Ordinal);
    readonly Dictionary<long, OutboxRow> outbox = [];
    readonly List<JournalEntry> journals = [];
    long nextOrder = 1;
    long nextDoc = 1;

    public string Kind => "memory";

    static Dictionary<string, Product> SeedProducts() => Catalog.Seed.ToDictionary(p => p.Sku, StringComparer.OrdinalIgnoreCase);

    public Task<PlaceResult> PlaceOrder(string idempotencyKey, PlaceOrderRequest request, DateTimeOffset now, CancellationToken ct = default)
    {
        lock (gate)
        {
            var hash = request.CustomerRef + "|" + string.Join(";", request.Lines.Select(l => l.Sku + ":" + l.Qty));
            if (ordersByKey.TryGetValue(idempotencyKey, out var existing))
            {
                if (existing.RequestHash != hash)
                    throw new OrderRejectedException("idempotency_key_reuse", "This Idempotency-Key was already used with a different request");
                return Task.FromResult(new PlaceResult(View(existing), true));
            }

            if (orders.Count >= orderCap)
                throw new OrderRejectedException(OrderRejectedException.DemoCap, "Demo cap reached: press Reset demo data");
            if (request.Lines.Count == 0 || request.Lines.Any(l => l.Qty <= 0))
                throw new OrderRejectedException("invalid_lines", "An order needs at least one line with a positive quantity");
            if (request.Lines.Any(l => !products.ContainsKey(l.Sku)))
                throw new OrderRejectedException("unknown_sku", "Unknown SKU");
            var need = request.Lines.GroupBy(l => products[l.Sku].Sku).Select(g => (Sku: g.Key, Qty: g.Sum(l => (long)l.Qty))).ToList();
            foreach (var (sku, qty) in need.OrderBy(n => n.Sku, StringComparer.Ordinal))
                if (products[sku].Stock < qty)
                    throw new OrderRejectedException("insufficient_stock", $"Not enough stock for {sku}");

            foreach (var (sku, qty) in need)
                products[sku] = products[sku] with { Stock = products[sku].Stock - (int)qty };

            var lines = request.Lines.Select(l => new OrderLineView(products[l.Sku].Sku, l.Qty, products[l.Sku].PriceCents)).ToList();
            var subtotal = lines.Sum(l => l.Qty * l.UnitPriceCents);
            var row = new OrderRow(nextOrder++, idempotencyKey, hash, request.CustomerRef, subtotal, OrderMath.Tax(subtotal), now, lines);
            orders[row.Id] = row;
            ordersByKey[idempotencyKey] = row;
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

    public Task<OrderView?> Order(long id, CancellationToken ct = default)
    {
        lock (gate) return Task.FromResult(orders.TryGetValue(id, out var o) ? View(o) : null);
    }

    public Task<StoreSnapshot> Snapshot(int recentOrders, CancellationToken ct = default)
    {
        lock (gate)
            return Task.FromResult(new StoreSnapshot(
                products.Values.OrderBy(p => p.Sku, StringComparer.Ordinal).ToList(),
                orders.Values.Reverse().Take(recentOrders).Select(View).ToList(),
                orders.Values.Select(o => new OrderState(o.Id, o.Subtotal + o.Tax, outbox[o.Id].Status, o.CreatedAt)).ToList(),
                CopyJournals()));
    }

    public Task<Claim> ClaimDue(int batch, DateTimeOffset now, int lockSeconds, CancellationToken ct = default)
    {
        lock (gate)
        {
            var open = outbox.Where(r => r.Value.Status is SyncStatus.Pending or SyncStatus.InFlight).ToList();
            var due = open.Where(r => r.Value.DueAt <= now).OrderBy(r => r.Value.DueAt).ThenBy(r => r.Key).Take(batch).ToList();
            var claimed = due.Select(r => r.Key).ToHashSet();
            var nextDue = open.Where(r => !claimed.Contains(r.Key)).Select(r => (DateTimeOffset?)r.Value.DueAt).Min();
            var items = new List<OutboxItem>();
            foreach (var (id, b) in due)
            {
                b.Status = SyncStatus.InFlight;
                b.DueAt = now.AddSeconds(lockSeconds);
                var o = orders[id];
                items.Add(new OutboxItem(id, OrderMath.ExternalRef(id), o.Subtotal, o.Tax, b.Attempts));
            }
            return Task.FromResult(new Claim(items, nextDue));
        }
    }

    public Task MarkPosted(long orderId, string erpDocId, DateTimeOffset now, CancellationToken ct = default)
    {
        lock (gate)
        {
            if (outbox.TryGetValue(orderId, out var b) && b.Status is SyncStatus.InFlight or SyncStatus.Pending)
                (b.Status, b.ErpDocId, b.LastError) = (SyncStatus.Posted, erpDocId, null);
        }
        return Task.CompletedTask;
    }

    public Task MarkFailed(long orderId, int attemptsSoFar, string error, DateTimeOffset nextAttemptAt, int maxAttempts, DateTimeOffset now, CancellationToken ct = default)
    {
        lock (gate)
        {
            if (outbox.TryGetValue(orderId, out var b) && b.Status is SyncStatus.InFlight or SyncStatus.Pending && b.Attempts == attemptsSoFar)
            {
                b.Attempts++;
                b.LastError = error.Length > 400 ? error[..400] : error;
                b.Status = b.Attempts >= maxAttempts ? SyncStatus.DeadLetter : SyncStatus.Pending;
                b.DueAt = nextAttemptAt;
            }
        }
        return Task.CompletedTask;
    }

    public Task<int> Requeue(long orderId, DateTimeOffset now, CancellationToken ct = default)
    {
        lock (gate)
        {
            if (!outbox.TryGetValue(orderId, out var b)) return Task.FromResult(0);
            (b.Status, b.Attempts, b.DueAt, b.ErpDocId) = (SyncStatus.Pending, 0, now, null);
            return Task.FromResult(1);
        }
    }

    public Task Reset(CancellationToken ct = default)
    {
        lock (gate)
        {
            orders.Clear();
            ordersByKey.Clear();
            outbox.Clear();
            journals.Clear();
            nextOrder = 1;
            nextDoc = 1;
            products.Clear();
            foreach (var p in Catalog.Seed) products[p.Sku] = p;
        }
        return Task.CompletedTask;
    }

    public Task<PostResult> PostJournal(string externalRef, long subtotalCents, long taxCents, DateTimeOffset now, CancellationToken ct = default)
    {
        lock (gate)
        {
            RequireNonNegative(subtotalCents, taxCents);
            if (journals.Find(j => j.ExternalRef == externalRef && j.EntryType == EntryTypes.Sale) is { } existing)
                return Task.FromResult(new PostResult(existing.DocId, true));
            return Task.FromResult(new PostResult(Append(externalRef, now, EntryTypes.Sale, OrderMath.Journal(subtotalCents, taxCents)), false));
        }
    }

    public Task<PostResult?> PostAdjustment(string externalRef, long subtotalCents, long taxCents, DateTimeOffset now, CancellationToken ct = default)
    {
        lock (gate)
        {
            RequireNonNegative(subtotalCents, taxCents);
            var posted = journals.Where(j => j.ExternalRef == externalRef).SelectMany(j => j.Lines).ToList();
            if (posted.Count == 0) return Task.FromResult<PostResult?>(null);
            var lines = OrderMath.Journal(subtotalCents, taxCents)
                .Select(want => (want.Account, Delta: want.DebitCents - want.CreditCents - posted.Where(l => l.Account == want.Account).Sum(l => l.DebitCents - l.CreditCents)))
                .Where(x => x.Delta != 0)
                .Select(x => new JournalLine(x.Account, Math.Max(x.Delta, 0), Math.Max(-x.Delta, 0)))
                .ToList();
            return Task.FromResult(lines.Count == 0 ? null : new PostResult(Append(externalRef, now, EntryTypes.Adjustment, lines), false));
        }
    }

    public Task<IReadOnlyList<JournalEntry>> Entries(CancellationToken ct = default)
    {
        lock (gate) return Task.FromResult<IReadOnlyList<JournalEntry>>(CopyJournals());
    }

    public Task Remove(string externalRef, CancellationToken ct = default)
    {
        lock (gate) journals.RemoveAll(j => j.ExternalRef == externalRef);
        return Task.CompletedTask;
    }

    public Task Tamper(string externalRef, long deltaCents, CancellationToken ct = default)
    {
        lock (gate)
        {
            var i = journals.FindIndex(j => j.ExternalRef == externalRef && j.EntryType == EntryTypes.Sale);
            if (i < 0) return Task.CompletedTask;
            journals[i] = journals[i] with
            {
                Lines = journals[i].Lines.Select(l => l.Account switch
                {
                    Accounts.Receivable => l with { DebitCents = l.DebitCents + deltaCents },
                    Accounts.Revenue => l with { CreditCents = l.CreditCents + deltaCents },
                    _ => l,
                }).ToList(),
            };
        }
        return Task.CompletedTask;
    }

    static void RequireNonNegative(long subtotalCents, long taxCents)
    {
        if (subtotalCents < 0 || taxCents < 0) throw new ArgumentOutOfRangeException(nameof(subtotalCents), "Journal amounts must not be negative");
    }

    string Append(string externalRef, DateTimeOffset now, string entryType, List<JournalLine> lines)
    {
        var doc = $"JE-{nextDoc++:D6}";
        journals.Add(new JournalEntry(doc, externalRef, now, entryType, lines));
        return doc;
    }

    List<JournalEntry> CopyJournals() => journals.Select(j => j with { Lines = [.. j.Lines] }).ToList();
}
