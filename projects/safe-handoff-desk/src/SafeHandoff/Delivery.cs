using System.Net;
using System.Text;
using System.Text.Json;

namespace SafeHandoff;

/// <summary>Sends a handoff, and finds out what happened when no answer comes.</summary>
public sealed class Delivery(Store store, PartnerSystem partner, ILogger<Delivery> log, TimeSpan patience)
{
    public static readonly TimeSpan CheckEvery = TimeSpan.FromSeconds(60);
    readonly HttpClient http = new() { Timeout = patience };

    static string Json(SortedDictionary<string, string> p) => JsonSerializer.Serialize(p);

    public static string NameOf(Send s) => Registry.Get(s.PartnerId).Name;

    /// <summary>The approval is for exactly what was on the screen. Anything changed since then is refused.</summary>
    public async Task Send(string visitor, string id, string approved, string fault)
    {
        store.Change(visitor, id, row =>
        {
            if (row.Send is { State: SendState.Sending or SendState.Unknown }) throw new Refusal(409, "A send is still open. Find out what happened to it first.");
            if (row.Send is { State: SendState.Delivered }) throw new Refusal(409, "The partner already has this handoff.");
            if (!row.Request.Checked) throw new Refusal(422, "Run it through the checks first.");
            var o = Rules.Work(row.Request);
            if (o.Blockers.Count > 0) throw new Refusal(422, "Not sent. " + string.Join(" ", o.Blockers));
            if (o.Hash != approved) throw new Refusal(409, "Not sent. Something changed after you read it. Look at the new version and approve that one.");
            row.Send = new()
            {
                Key = row.Send?.Key ?? "HO-" + Guid.NewGuid().ToString("N")[..10].ToUpperInvariant(),
                PartnerId = row.Request.PartnerId, Payload = o.Payload, Hash = o.Hash, Attempts = row.Send?.Attempts ?? 0,
            };
            Begin(row, "Approved and sent");
            return 0;
        });
        await Put(visitor, id, fault);
    }

    public async Task Resend(string visitor, string id)
    {
        store.Change(visitor, id, row =>
        {
            if (row.Send is not { State: SendState.Unknown or SendState.NotReceived } s) throw new Refusal(409, "There is no open send to repeat.");
            var o = Rules.Work(row.Request);
            if (o.Blockers.Count > 0 || o.Hash != s.Hash)
                throw new Refusal(409, s.State == SendState.Unknown
                    ? "Not sent again. What may be shared has changed. Check with the partner first."
                    : "Not sent again. What may be shared has changed. Approve the new version.");
            Begin(row, "Sent again with the same key");
            return 0;
        });
        await Put(visitor, id, "");
    }

    void Begin(Row row, string what)
    {
        row.Send!.State = SendState.Sending;
        row.Send.Attempts++;
        row.Send.Problem = "";
        row.Due = store.Clock.GetUtcNow() + TimeSpan.FromSeconds(15);
        row.Log($"{what} to {NameOf(row.Send)}. Key {row.Send.Key}, try {row.Send.Attempts}.");
    }

    async Task Put(string visitor, string id, string fault)
    {
        var s = store.Get(visitor, id)?.Row.Send;
        if (s is null) return;
        try
        {
            using var request = new HttpRequestMessage(HttpMethod.Put, new Uri(partner.Address, $"handoffs/{s.Key}")) { Content = new StringContent(Json(s.Payload), Encoding.UTF8, "application/json") };
            if (fault.Length > 0) request.Headers.Add("X-Demo-Fault", fault);
            using var answer = await http.SendAsync(request);
            if (answer.IsSuccessStatusCode) Settle(visitor, id, SendState.Delivered, $"{NameOf(s)} confirmed: they have it.");
            else if (answer.StatusCode is HttpStatusCode.UnprocessableEntity or HttpStatusCode.Conflict)
                Settle(visitor, id, SendState.Refused, $"{NameOf(s)} said no: {JsonDocument.Parse(await answer.Content.ReadAsStringAsync()).RootElement.GetProperty("reason").GetString()}");
            else Settle(visitor, id, SendState.Unknown, $"{NameOf(s)} answered with an error. They may or may not have it.");
        }
        catch (Exception e) when (e is TaskCanceledException or HttpRequestException)
        {
            Settle(visitor, id, SendState.Unknown, $"No answer from {NameOf(s)} in {patience.TotalSeconds:0.#} seconds. They may or may not have it.");
        }
    }

    /// <summary>Asks the partner by key. This never creates a copy.</summary>
    public async Task Check(string visitor, string id, bool byItself = false)
    {
        var s = store.Get(visitor, id)?.Row.Send;
        if (s is not { State: SendState.Unknown or SendState.NotReceived or SendState.Sending }) throw new Refusal(409, "There is no open send to check.");
        var who = byItself ? "Asked again by itself" : "Asked";
        try
        {
            using var answer = await http.GetAsync(new Uri(partner.Address, $"handoffs/{s.Key}"));
            if (answer.IsSuccessStatusCode) Settle(visitor, id, SendState.Delivered, $"{who}: {NameOf(s)} has it. Nothing was sent twice.");
            else if (answer.StatusCode == HttpStatusCode.NotFound) Settle(visitor, id, SendState.NotReceived, $"{who}: {NameOf(s)} does not have it. It is safe to send again.");
            else Settle(visitor, id, SendState.Unknown, $"{who}: {NameOf(s)} answered with an error. Still unknown.");
        }
        catch (Exception e) when (e is TaskCanceledException or HttpRequestException)
        {
            Settle(visitor, id, SendState.Unknown, $"{who}: no answer. Still unknown.");
        }
    }

    void Settle(string visitor, string id, SendState state, string said)
    {
        try
        {
            store.Change(visitor, id, row =>
            {
                if (row.Send is not { } s || s.State is SendState.Delivered) return 0;
                s.State = state;
                s.Problem = state == SendState.Delivered ? "" : said;
                row.Due = state == SendState.Unknown ? store.Clock.GetUtcNow() + CheckEvery : null;
                row.Log(said);
                if (state == SendState.Delivered)
                {
                    // Worked out now, not at approval: the number may have answered STOP in between.
                    var text = Rules.Work(row.Request).Text;
                    (s.TextSent, s.TextWhy) = (text.Body, text.Why);
                    row.Log(text.Body is null ? "No text to the young person or family: " + text.Why : "Text handed to the text service (simulated).");
                }
                return 0;
            });
            log.LogInformation("handoff state {State}", state);
        }
        catch (Refusal) { }
    }

    /// <summary>Fields the partner holds although the person has since said no.</summary>
    public static List<Kind> Withdrawn(Row row) => row.Send is not { State: SendState.Delivered } s ? []
        : [.. Enum.GetValues<Kind>().Where(k => k is < Kind.Justice && s.Payload.ContainsKey(Rules.KeyOf(k)) && !row.Request.AgreedNow.Contains(k))];

    public async Task Remove(string visitor, string id)
    {
        var row = store.Get(visitor, id)?.Row ?? throw new Refusal(404, "This request is gone.");
        var kinds = Withdrawn(row);
        if (kinds.Count == 0) throw new Refusal(409, "There is nothing to remove.");
        var fields = kinds.Select(Rules.KeyOf).Append("note").ToList();
        if (kinds.Contains(Kind.Callback)) fields.Add("contact");
        try
        {
            foreach (var f in fields)
                using (var answer = await http.DeleteAsync(new Uri(partner.Address, $"handoffs/{row.Send!.Key}/facts/{f}"))) answer.EnsureSuccessStatusCode();
        }
        catch (Exception e) when (e is TaskCanceledException or HttpRequestException) { throw new Refusal(424, $"{NameOf(row.Send!)} did not answer. The removal is still open."); }
        store.Change(visitor, id, now =>
        {
            foreach (var f in fields) now.Send?.Payload.Remove(f);
            now.Send?.Removed.AddRange(kinds.Select(k => Rules.KindLabels[k]).Except(now.Send.Removed));
            now.Log($"{NameOf(row.Send!)} removed: {string.Join(", ", kinds.Select(k => Rules.KindLabels[k].ToLowerInvariant()))}, and the note.");
            return 0;
        });
    }

    /// <summary>What the partner's own system holds, read from it.</summary>
    public async Task<SortedDictionary<string, string>?> PartnerCopy(string key)
    {
        try { return JsonSerializer.Deserialize<SortedDictionary<string, string>>(await http.GetStringAsync(new Uri(partner.Address, $"handoffs/{key}"))); }
        catch (Exception e) when (e is TaskCanceledException or HttpRequestException) { return null; }
    }
}

public sealed class Sweeper(Store store, Delivery delivery, PartnerSystem partner, ILogger<Sweeper> log) : BackgroundService
{
    public static readonly TimeSpan Keep = TimeSpan.FromHours(2);

    protected override async Task ExecuteAsync(CancellationToken stop)
    {
        var n = 0;
        while (!stop.IsCancellationRequested)
        {
            try
            {
                foreach (var (visitor, id) in store.Due())
                    try { await delivery.Check(visitor, id, byItself: true); } catch (Refusal) { }
                if (n++ % 60 == 0) { store.Purge(Keep, 300); partner.Purge(Keep * 2); }
                await Task.Delay(TimeSpan.FromSeconds(1), stop);
            }
            catch (OperationCanceledException) when (stop.IsCancellationRequested) { return; }
            catch (Exception e) { log.LogError("sweep failed: {Type}", e.GetType().Name); await Task.Delay(TimeSpan.FromSeconds(5), CancellationToken.None); }
        }
    }
}
