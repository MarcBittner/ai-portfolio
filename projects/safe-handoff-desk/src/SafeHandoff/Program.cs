using System.Text.Json;
using System.Text.Json.Serialization;
using System.Text.RegularExpressions;
using SafeHandoff;

var builder = WebApplication.CreateBuilder(args);
if (Environment.GetEnvironmentVariable("PORT") is { Length: > 0 } port) builder.WebHost.UseUrls($"http://0.0.0.0:{port}");
builder.WebHost.ConfigureKestrel(k => k.Limits.MaxRequestBodySize = 32 * 1024);
builder.Logging.AddFilter("Microsoft", LogLevel.Warning).AddFilter("System.Net.Http", LogLevel.Warning);

var folder = builder.Configuration["DATA_DIR"] ?? Path.Combine(Path.GetTempPath(), "safe-handoff-desk");
var patience = TimeSpan.FromSeconds(double.TryParse(builder.Configuration["PARTNER_TIMEOUT"], System.Globalization.CultureInfo.InvariantCulture, out var t) ? t : 1.5);
var llmTimeout = TimeSpan.FromSeconds(double.TryParse(builder.Configuration["LLM_TIMEOUT"], System.Globalization.CultureInfo.InvariantCulture, out var l) ? l : 15);
builder.Services.AddSingleton(new Store(folder, TimeProvider.System));
builder.Services.AddSingleton(_ => new PartnerSystem(folder, patience * 2));
builder.Services.AddSingleton(sp => new Delivery(sp.GetRequiredService<Store>(), sp.GetRequiredService<PartnerSystem>(), sp.GetRequiredService<ILogger<Delivery>>(), patience));
builder.Services.AddSingleton(new Model(new HttpClient { Timeout = llmTimeout }, builder.Configuration["LLM_GATEWAY_URL"]));
builder.Services.AddHostedService<Sweeper>();
builder.Services.Configure<RouteHandlerOptions>(o => o.ThrowOnBadRequest = true);
builder.Services.ConfigureHttpJsonOptions(o => o.SerializerOptions.UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow);

var app = builder.Build();
await app.Services.GetRequiredService<PartnerSystem>().Start();
app.Services.GetRequiredService<Store>().Recover();

app.Use(async (ctx, next) =>
{
    var h = ctx.Response.Headers;
    h.ContentSecurityPolicy = "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'";
    h.XContentTypeOptions = "nosniff";
    h["Referrer-Policy"] = "no-referrer";
    if (ctx.Request.Path.StartsWithSegments("/api")) h.CacheControl = "private, no-store";
    try { await next(); }
    catch (Refusal e) { await Say(ctx, e.Status, e.Message); }
    catch (BadHttpRequestException e) { await Say(ctx, e.StatusCode, e.StatusCode == 413 ? "That is too long." : "The server could not read that request."); }
    catch (Exception e) when (!ctx.Response.HasStarted)
    {
        app.Logger.LogError("request failed: {Type} {Code} {At}", e.GetType().Name, (e as Microsoft.Data.Sqlite.SqliteException)?.SqliteExtendedErrorCode, e.StackTrace?.Split((char)10).FirstOrDefault()?.Trim());
        await Say(ctx, 500, "Something went wrong here. Nothing was sent. Reload the page and look at the request before you go on.");
    }
});
app.UseDefaultFiles();
app.UseStaticFiles();

app.MapGet("/health", (Store store) => store.Alive() ? Results.Json(new { ok = true }) : Results.StatusCode(500));

var api = app.MapGroup("/api").AddEndpointFilter(async (ctx, next) =>
{
    if (!VisitorId().IsMatch(Visitor(ctx.HttpContext))) throw new Refusal(422, "This page sent no visitor id. Reload it.");
    return await next(ctx);
});

api.MapGet("/desk", async (HttpContext ctx, Store store, Delivery delivery, Model model) => await Desk(Visitor(ctx), store, delivery, model));
api.MapPost("/reset", async (HttpContext ctx, Store store, Delivery delivery, Model model, PartnerSystem partner) =>
{
    foreach (var key in store.Reset(Visitor(ctx))) partner.Forget(key);
    return await Desk(Visitor(ctx), store, delivery, model);
});

api.MapPost("/requests", (NewRequest n, HttpContext ctx, Store store) =>
{
    var (name, message) = (n.Name?.Trim() ?? "", n.Message?.Trim() ?? "");
    if (name.Length is < 1 or > 30) throw new Refusal(422, "Give a first name of 1 to 30 letters.");
    if (message.Length is < 1 or > 2000) throw new Refusal(422, "The message needs 1 to 2000 characters.");
    if (n.Age is < 10 or > 99) throw new Refusal(422, "The age must be 10 to 99.");
    if (!Registry.Counties.Contains(n.County)) throw new Refusal(422, "Pick a county from the list.");
    var r = new Request { Id = "own-" + Guid.NewGuid().ToString("N")[..8], Name = name, Age = n.Age, County = n.County!, Phone = "555-0100", PhoneUse = n.PhoneUse, Message = message };
    var needs = Words.Read(message).Where(f => f.Kind == Kind.Need).Select(f => f.Value).ToList();
    r.PartnerId = (Registry.Partners.FirstOrDefault(p => Registry.WhyNoFit(p, r, needs) is null) ?? Registry.Partners.FirstOrDefault(p => needs.Any(p.Needs.Contains)) ?? Registry.Partners[0]).Id;
    store.Desk(Visitor(ctx));
    store.Add(Visitor(ctx), r);
    return Results.Json(new { r.Id });
});

api.MapPost("/requests/{id}/check", async (string id, HttpContext ctx, Store store, Delivery delivery, Model model) =>
{
    var visitor = Visitor(ctx);
    var before = store.Change(visitor, id, row => { row.Request.Checked = true; return row.Request; });
    if (model.Connected && before.Model is null && !Rules.Work(before).Danger) await UseModel(visitor, before, store, model);
    return await One(visitor, id, store, delivery);
});

api.MapPost("/requests/{id}/prototype", async (string id, HttpContext ctx, Store store, Delivery delivery, Model model) =>
{
    var visitor = Visitor(ctx);
    var r = store.Get(visitor, id)?.Row.Request ?? throw new Refusal(404, "This request is gone.");
    if (!model.Connected) throw new Refusal(409, "No model is connected. The stand-in draft stays.");
    if (Rules.Work(r).Danger) throw new Refusal(409, "The message speaks of danger, so it is not given to a model. The stand-in draft stays.");
    if (!Budget(visitor, store, model)) throw new Refusal(409, "The model calls for today are used up. The stand-in draft stays.");
    try
    {
        var (email, text) = await model.Prototype(r, visitor);
        store.Change(visitor, id, row => { (row.Request.ModelPrototypeEmail, row.Request.ModelPrototypeText) = (email, text); return 0; });
    }
    catch (Exception e) when (ModelFailed(e)) { throw new Refusal(424, "The model did not give a usable answer. The stand-in draft stays."); }
    return await One(visitor, id, store, delivery);
});

api.MapPost("/requests/{id}/agreed", (string id, AgreedChange c, HttpContext ctx, Store store, Delivery delivery) => Edit(ctx, id, store, delivery, c.On, row =>
{
    var list = row.Request.Agreed.TryGetValue(row.Request.PartnerId, out var a) ? a : row.Request.Agreed[row.Request.PartnerId] = [];
    if (!c.On)
    {
        if (!list.Remove(c.Kind)) return;
        row.Log($"{row.Request.Name} took back: {Rules.KindLabels[c.Kind].ToLowerInvariant()}.");
    }
    else if (!list.Contains(c.Kind)) list.Add(c.Kind);
}));

api.MapPost("/requests/{id}/partner", (string id, PartnerChange c, HttpContext ctx, Store store, Delivery delivery) => Edit(ctx, id, store, delivery, true, row =>
{
    if (!Registry.Partners.Any(p => p.Id == c.PartnerId)) throw new Refusal(422, "This partner is not on the list.");
    row.Request.PartnerId = c.PartnerId!;
    (row.Request.ModelPrototypeEmail, row.Request.ModelPrototypeText) = (null, null);
}));

api.MapPost("/requests/{id}/phone", (string id, PhoneChange c, HttpContext ctx, Store store, Delivery delivery) => Edit(ctx, id, store, delivery, c.PhoneUse == PhoneUse.Mine, row =>
{
    if (row.Send is { State: SendState.Delivered }) throw new Refusal(409, "The text is already out.");
    row.Request.PhoneUse = c.PhoneUse;
}));

api.MapPost("/requests/{id}/pick", (string id, Pick c, HttpContext ctx, Store store, Delivery delivery) => Edit(ctx, id, store, delivery, true, row =>
{
    if (Rules.Work(row.Request).Facts.All(f => f.Kind != c.Kind || f.Value != c.Value)) throw new Refusal(422, "That value is not in the message.");
    row.Request.Picked[c.Kind] = c.Value!;
}));

api.MapPost("/requests/{id}/answer", (string id, Pick c, HttpContext ctx, Store store, Delivery delivery) => Edit(ctx, id, store, delivery, true, row =>
{
    row.Request.Answers[c.Kind] = Rules.Answer(c.Kind, c.Value ?? "") ?? throw new Refusal(422, c.Kind == Kind.Children ? "Give ages under 18 as numbers, such as 3, 7." : "Pick an answer from the list.");
    row.Log($"Asked {row.Request.Name} and wrote down: {Rules.KindLabels[c.Kind].ToLowerInvariant()}.");
}));

api.MapPost("/requests/{id}/note", (string id, NoteChange c, HttpContext ctx, Store store, Delivery delivery) => Edit(ctx, id, store, delivery, true, row =>
{
    var note = c.Note?.Trim();
    if (note?.Length > 1000) throw new Refusal(422, "A note holds 300 characters at most.");
    row.Request.OwnNote = string.IsNullOrEmpty(note) ? null : note;
}));

api.MapPost("/requests/{id}/stop", (string id, HttpContext ctx, Store store, Delivery delivery) => Edit(ctx, id, store, delivery, true, row =>
{
    if (row.Request.Stopped) return;
    (row.Request.Checked, row.Request.Stopped) = (true, true);
    row.Log("A person read danger in the message and stopped the handoff.");
}));

api.MapPost("/requests/{id}/take", (string id, HttpContext ctx, Store store, Delivery delivery) => Edit(ctx, id, store, delivery, false, row =>
{
    if (!Rules.Work(row.Request).Danger) throw new Refusal(409, "There is no danger stop on this request.");
    if (row.Request.TakenAt is not null) return;
    row.Request.TakenAt = store.Clock.GetUtcNow();
    row.Log("A person took this request. Nothing is sent by the app.");
}));

api.MapPost("/requests/{id}/send", async (string id, SendOrder c, HttpContext ctx, Store store, Delivery delivery) =>
{
    if (c.PartnerSystem is not ("ok" or "saved" or "lost" or "refuse")) throw new Refusal(422, "Pick what the partner's system does.");
    await delivery.Send(Visitor(ctx), id, c.Hash ?? "", c.PartnerSystem == "ok" ? "" : c.PartnerSystem);
    return await One(Visitor(ctx), id, store, delivery);
});
api.MapPost("/requests/{id}/resend", async (string id, HttpContext ctx, Store store, Delivery delivery) => { await delivery.Resend(Visitor(ctx), id); return await One(Visitor(ctx), id, store, delivery); });
api.MapPost("/requests/{id}/ask-partner", async (string id, HttpContext ctx, Store store, Delivery delivery) => { await delivery.Check(Visitor(ctx), id); return await One(Visitor(ctx), id, store, delivery); });
api.MapPost("/requests/{id}/remove", async (string id, HttpContext ctx, Store store, Delivery delivery) => { await delivery.Remove(Visitor(ctx), id); return await One(Visitor(ctx), id, store, delivery); });
api.MapGet("/requests/{id}", (string id, HttpContext ctx, Store store, Delivery delivery) => One(Visitor(ctx), id, store, delivery));
api.MapFallback(() => { throw new Refusal(404, "There is nothing at this address."); });

app.Run();

static string Visitor(HttpContext ctx) => ctx.Request.Headers["X-Visitor"].ToString();

static Task Say(HttpContext ctx, int status, string message)
{
    ctx.Response.StatusCode = status;
    return ctx.Response.WriteAsJsonAsync(new { message });
}

static async Task<object> One(string visitor, string id, Store store, Delivery delivery)
{
    var (row, events) = store.Get(visitor, id) ?? throw new Refusal(404, "This request is gone. The sample data was reset.");
    return await Views.Of(row, events, delivery);
}

static async Task<object> Desk(string visitor, Store store, Delivery delivery, Model model) => new
{
    model = model.Connected,
    counties = Registry.Counties,
    kinds = Rules.KindLabels,
    partners = Registry.Partners.Select(p => new { p.Id, p.Name, p.Offers, p.MinAge, p.MaxAge, p.Counties, p.Required, p.Optional }),
    requests = await Task.WhenAll(store.Desk(visitor).Select(x => Views.Of(x.Row, x.Events, delivery))),
};

// widens: the change could let more out. Taking something back must work at every moment, also while a send is open.
static async Task<object> Edit(HttpContext ctx, string id, Store store, Delivery delivery, bool widens, Action<Row> change)
{
    store.Change(Visitor(ctx), id, row =>
    {
        if (widens && row.Send is { State: SendState.Sending or SendState.Unknown }) throw new Refusal(409, "A send is still open. Find out what happened to it first.");
        if (widens && row.Send is { State: SendState.Delivered }) throw new Refusal(409, "This handoff is delivered. You can still take a yes back.");
        change(row);
        return 0;
    });
    return await One(Visitor(ctx), id, store, delivery);
}

static bool Budget(string visitor, Store store, Model model) => store.TakeModelCall(visitor, 20) && model.TakeOfDay();
static bool ModelFailed(Exception e) => e is HttpRequestException or TaskCanceledException or JsonException or InvalidOperationException or KeyNotFoundException or IndexOutOfRangeException;

static async Task UseModel(string visitor, Request before, Store store, Model model)
{
    ModelRead? read = null;
    string? note = null, noteFor = null, held = null, problem = null;
    try
    {
        if (!Budget(visitor, store, model)) throw new InvalidOperationException("budget");
        read = await model.Read(before.Message, visitor);
        before.Model = read;
        var o = Rules.Work(before);
        if (o.Blockers.Count == 0 && Budget(visitor, store, model))
        {
            note = await model.Note(o.Payload, visitor);
            noteFor = Rules.NoteKey(o.Payload);
            (before.ModelNote, before.ModelNoteFor) = (note, noteFor);
            if (Rules.JudgeModelNote(before) is { Count: > 0 } findings) (held, note) = (string.Join(" ", findings.Select(f => $"\"{f.Words}\": {f.Why}")), null);
        }
    }
    catch (Exception e) when (ModelFailed(e))
    {
        problem = read is null ? "The model gave no usable answer. The word rules read this message." : "The model read the message but gave no usable note. The rules wrote the note.";
    }
    store.Change(visitor, before.Id, row =>
    {
        var r = row.Request;
        (r.Model, r.ModelNote, r.ModelNoteFor, r.ModelNoteHeld, r.ModelProblem) = (read, note, noteFor, held, problem);
        return 0;
    });
}

public sealed record NewRequest(string? Name, int Age, string? County, PhoneUse PhoneUse, string? Message);
public sealed record AgreedChange(Kind Kind, bool On);
public sealed record PartnerChange(string? PartnerId);
public sealed record PhoneChange(PhoneUse PhoneUse);
public sealed record Pick(Kind Kind, string? Value);
public sealed record NoteChange(string? Note);
public sealed record SendOrder(string? Hash, string? PartnerSystem);

public partial class Program
{
    [GeneratedRegex("^[a-zA-Z0-9-]{16,64}$")] private static partial Regex VisitorId();
}
