namespace OrderLedger.Api;

public record ErpOutageRequest(bool On);
public record CountRequest(int Count);
public record DriftRequest(string Kind);

public static class Endpoints
{
    const int MaxInjectedFaults = 20;
    const long DriftCents = 500;

    public static void MapShopApi(this IEndpointRouteBuilder app)
    {
        var api = app.MapGroup("/api").AddEndpointFilter(RefreshAfterWrite);

        api.MapPost("/orders", async (HttpRequest http, PlaceOrderRequest body, IOrderStore store, TimeProvider time, CancellationToken ct) =>
        {
            var key = http.Headers["Idempotency-Key"].ToString();
            if (OrderRules.Validate(key, body) is { } problem)
                return Results.Problem(problem, statusCode: StatusCodes.Status400BadRequest);
            try
            {
                var r = await store.PlaceOrder(key, body, time.GetUtcNow(), ct);
                return Results.Json(new { order = r.Order, duplicate = r.Duplicate }, statusCode: r.Duplicate ? 200 : 201);
            }
            catch (OrderRejectedException e)
            {
                return Results.Json(new { code = e.Code, message = e.Message }, statusCode: e.Code == OrderRejectedException.DemoCap ? 429 : 409);
            }
        });

        api.MapPost("/webhooks/shopify/orders-create", async (HttpRequest http, ShopifyIntake intake, CancellationToken ct) =>
        {
            if (await ReadCapped(http, ShopifyIntake.MaxBodyBytes, ct) is not { } body)
                return Results.Json(new { code = "too_large", message = "Body exceeds the webhook size limit" }, statusCode: 413);
            var o = await intake.Handle(body, http.Headers[ShopifyIntake.SignatureHeader].ToString(), ct);
            return Results.Json(o.Body, statusCode: o.Status);
        });
    }

    public static void MapReadApi(this IEndpointRouteBuilder app)
    {
        app.MapGet("/health", (IOrderStore store) => Results.Ok(new { status = "ok", store = store.Kind }));

        var api = app.MapGroup("/api");

        api.MapGet("/dashboard", async (DashboardCache cache, Views views, CancellationToken ct) =>
        {
            var s = await cache.Get(ct);
            return Results.Ok(new
            {
                status = views.Status(s),
                products = s.Products,
                orders = s.RecentOrders,
                ledger = s.Journals,
                reconciliation = views.Reconciliation(s),
                jde = views.JdeBatch(s),
            });
        });
        api.MapGet("/status", async (DashboardCache cache, Views views, CancellationToken ct) => Results.Ok(views.Status(await cache.Get(ct))));
        api.MapGet("/products", async (DashboardCache cache, CancellationToken ct) => Results.Ok((await cache.Get(ct)).Products));
        api.MapGet("/orders", async (DashboardCache cache, CancellationToken ct) => Results.Ok((await cache.Get(ct)).RecentOrders));
        api.MapGet("/orders/{id:long}", async (long id, IOrderStore store, CancellationToken ct) =>
            await store.Order(id, ct) is { } o ? Results.Ok(o) : Results.NotFound());
        api.MapGet("/ledger", async (DashboardCache cache, CancellationToken ct) => Results.Ok((await cache.Get(ct)).Journals));
        api.MapGet("/reconciliation", async (DashboardCache cache, Views views, CancellationToken ct) => Results.Ok(views.Reconciliation(await cache.Get(ct))));
        api.MapGet("/jde/f0911", async (DashboardCache cache, Views views, CancellationToken ct) => Results.Ok(views.JdeBatch(await cache.Get(ct))));
        api.MapGet("/jde/f0911.csv", async (DashboardCache cache, Views views, CancellationToken ct) =>
            Results.Text(JdeF0911.ToCsv(views.JdeBatch(await cache.Get(ct))), "text/csv"));
    }

    public static void MapDemoApi(this IEndpointRouteBuilder app)
    {
        var api = app.MapGroup("/api").AddEndpointFilter(RefreshAfterWrite);

        api.MapPost("/webhooks/shopify/sample", async (string? mode, SampleWebhooks samples, CancellationToken ct) =>
            Results.Ok(await samples.Send(mode is "replay" or "bad-signature" ? mode : "new", ct)));

        api.MapPost("/sync/run", async (OutboxProcessor processor, CancellationToken ct) => Results.Ok(new { posted = await processor.RunOnce(ct) }));

        api.MapPost("/reconciliation/repair", async (LedgerRepair repair, CancellationToken ct) => Results.Ok(await repair.Run(ct)));

        api.MapPost("/erp/outage", (ErpOutageRequest r, ErpFaults faults) => { faults.SetOutage(r.On); return Results.Ok(Erp(faults)); });
        api.MapPost("/erp/fail-next", (CountRequest r, ErpFaults faults) => { faults.FailNext(Math.Clamp(r.Count, 0, MaxInjectedFaults)); return Results.Ok(Erp(faults)); });
        api.MapPost("/erp/lose-reply", (CountRequest r, ErpFaults faults) => { faults.LoseReplyNext(Math.Clamp(r.Count, 0, MaxInjectedFaults)); return Results.Ok(Erp(faults)); });

        api.MapPost("/erp/drift", async (DriftRequest r, IErpLedger ledger, IErpSandbox sandbox, ILoggerFactory logs, CancellationToken ct) =>
        {
            if (r.Kind is not ("delete" or "tamper"))
                return Results.Problem("kind must be 'delete' or 'tamper'", statusCode: StatusCodes.Status400BadRequest);
            var target = (await ledger.Entries(ct)).LastOrDefault(e => e.EntryType == EntryTypes.Sale);
            if (target is null) return Results.Json(new { message = "No journals in the ERP yet" }, statusCode: 409);
            // A constant, not the request string, so nothing a caller typed reaches the log.
            var kind = r.Kind == "delete" ? "delete" : "tamper";
            if (kind == "delete") await sandbox.Remove(target.ExternalRef, ct);
            else await sandbox.Tamper(target.ExternalRef, DriftCents, ct);
            logs.CreateLogger("Demo").LogWarning("Demo drift {Kind} applied to {ExternalRef}", kind, target.ExternalRef);
            return Results.Ok(new { externalRef = target.ExternalRef, kind });
        });

        api.MapPost("/demo/reset", async (IOrderStore store, ErpFaults faults, OutboxProcessor processor, ILoggerFactory logs, CancellationToken ct) =>
        {
            faults.Clear();
            await processor.Exclusive(() => store.Reset(ct), ct);
            logs.CreateLogger("Demo").LogWarning("Demo data reset");
            return Results.Ok();
        });
    }

    static object Erp(ErpFaults faults)
    {
        var (outage, failNext, loseReplyNext) = faults.State;
        return new { outage, failNext, loseReplyNext };
    }

    /// <summary>After any write, readers get fresh data and the worker looks for new work.</summary>
    static async ValueTask<object?> RefreshAfterWrite(EndpointFilterInvocationContext context, EndpointFilterDelegate next)
    {
        var services = context.HttpContext.RequestServices;
        try
        {
            return await next(context);
        }
        finally
        {
            services.GetRequiredService<DashboardCache>().Invalidate();
            services.GetRequiredService<OutboxSignal>().Wake();
        }
    }

    /// <summary>Reads the raw body, which the signature is computed over; null when it exceeds <paramref name="limit"/>.</summary>
    static async Task<byte[]?> ReadCapped(HttpRequest request, int limit, CancellationToken ct)
    {
        if (request.ContentLength > limit) return null;
        using var body = new MemoryStream();
        var buffer = new byte[8192];
        int read;
        while ((read = await request.Body.ReadAsync(buffer, ct)) > 0)
        {
            if (body.Length + read > limit) return null;
            body.Write(buffer, 0, read);
        }
        return body.ToArray();
    }
}
