using Underwriting.Api.Pulls;

namespace Underwriting.Api;

public static class Endpoints
{
    const int ListSize = 50;
    const int AuditSize = 100;
    const string ReviewerHeader = "X-Reviewer";
    const string KeyHeader = "Idempotency-Key";

    public static void MapReadApi(this IEndpointRouteBuilder app)
    {
        app.MapGet("/health", (IUnderwritingStore store) => Results.Ok(new { status = "ok", store = store.Kind }));

        app.MapGet("/api/config", (IUnderwritingStore store, ApiOptions options) => Results.Ok(new
        {
            store = store.Kind,
            demo = options.Demo,
            leaseSeconds = (int)options.Lease.TotalSeconds,
            reviewers = options.Reviewers,
            reasonCodes = ReasonCodes.All.Select(r => new { code = r.Key, text = r.Value }),
            presets = options.Demo ? Presets.All : [],
        }));

        app.MapGet("/api/rules", async (RuleSetCache ruleSets, TimeProvider time, CancellationToken ct) =>
        {
            var sets = await ruleSets.All(ct);
            return Results.Ok(new
            {
                current = RuleSet.InEffect(sets, time.GetUtcNow()),
                versions = sets.OrderBy(s => s.Version).Select(s => new { version = s.Version, effectiveFrom = s.EffectiveFrom }),
            });
        });

        // Applicant data. The demo's is made up and public; anywhere else only a reviewer may read it.
        var records = app.MapGroup("/api").AddEndpointFilter(ReviewerUnlessDemo);

        records.MapGet("/applications", async (IUnderwritingStore store, CancellationToken ct) => Results.Ok(await store.Applications(ListSize, ct)));

        records.MapGet("/applications/{id:long}", async (long id, IUnderwritingStore store, Views views, CancellationToken ct) =>
            await store.Application(id, ct) is { } a ? Results.Ok(await views.Detail(a, ct)) : Results.NotFound());

        records.MapGet("/reviews", async (IUnderwritingStore store, Views views, CancellationToken ct) =>
            Results.Ok((await store.Queue(ListSize, ct)).Select(views.Review)));

        records.MapGet("/audit", async (long? applicationId, IUnderwritingStore store, CancellationToken ct) =>
            Results.Ok(await store.Audit(applicationId, AuditSize, ct)));
    }

    public static void MapWriteApi(this IEndpointRouteBuilder app)
    {
        var api = app.MapGroup("/api").AddEndpointFilter(BusinessErrors);

        api.MapPost("/applications", async (HttpRequest http, SubmitRequest body, ApiOptions options, DecisionService decisions, Views views, CancellationToken ct) =>
        {
            var key = http.Headers[KeyHeader].ToString();
            if (!Validation.IsIdempotencyKey(key)) return BadKey();
            var (submission, problem) = Validation.Check(body, options.Demo);
            if (submission is null) return BadRequest(problem!);

            var saved = await decisions.Submit(key, submission, ct);
            return Results.Json(new { application = await views.Detail(saved.Application, ct), duplicate = saved.Duplicate },
                statusCode: saved.Duplicate ? StatusCodes.Status200OK : StatusCodes.Status201Created);
        })
            // The reply carries the credit file for whatever SSN was sent.
            .AddEndpointFilter(ReviewerUnlessDemo);

        api.MapPost("/applications/{id:long}/replay", async (long id, DecisionService decisions, CancellationToken ct) =>
            await decisions.Replay(id, ct) is { } replay ? Results.Ok(replay) : Results.NotFound())
            .AddEndpointFilter(ReviewerUnlessDemo);

        api.MapPost("/applications/{id:long}/override", async (long id, HttpRequest http, OverrideRequest body, ApiOptions options, ReviewService reviews, Views views, CancellationToken ct) =>
        {
            if (Reviewer(http, options) is not { } reviewer) return UnknownReviewer();
            var item = await reviews.Override(id, reviewer, body.Reason, ct);
            return Results.Json(views.Review(item), statusCode: StatusCodes.Status201Created);
        });

        api.MapPost("/reviews/claim-next", async (HttpRequest http, ApiOptions options, ReviewService reviews, Views views, CancellationToken ct) =>
        {
            if (Reviewer(http, options) is not { } reviewer) return UnknownReviewer();
            return await reviews.ClaimNext(reviewer, ct) is { } item ? Results.Ok(views.Review(item)) : Results.NoContent();
        });

        api.MapPost("/reviews/{id:long}/claim", async (long id, HttpRequest http, ApiOptions options, ReviewService reviews, Views views, CancellationToken ct) =>
        {
            if (Reviewer(http, options) is not { } reviewer) return UnknownReviewer();
            return Results.Ok(views.Review(await reviews.Claim(id, reviewer, ct)));
        });

        api.MapPost("/reviews/{id:long}/actions", async (long id, HttpRequest http, ActionRequest body, ApiOptions options, ReviewService reviews, Views views, CancellationToken ct) =>
        {
            if (Reviewer(http, options) is not { } reviewer) return UnknownReviewer();
            var key = http.Headers[KeyHeader].ToString();
            if (!Validation.IsIdempotencyKey(key)) return BadKey();
            // A missing action must not bind to the enum's first value, which is Approve.
            if (body.Action is not { } kind || !Enum.IsDefined(kind)) return BadRequest("action must be Approve, Decline or RequestInfo");
            return Results.Ok(views.Review(await reviews.Act(id, reviewer, key, kind, body, ct)));
        });
    }

    public static void MapDemoApi(this IEndpointRouteBuilder app)
    {
        var api = app.MapGroup("/api/demo");

        api.MapGet("/providers", (IProviderControls providers) => Results.Ok(providers.All));

        api.MapPost("/providers/{source}", (string source, ProviderUpdate body, IProviderControls providers) =>
        {
            if (body.FailNext is < 0 or > Validation.MaxFailNext) return BadRequest($"failNext must be 0 to {Validation.MaxFailNext}");
            if (body.LatencyMs is < 0 or > Validation.MaxLatencyMs) return BadRequest($"latencyMs must be 0 to {Validation.MaxLatencyMs}");
            return providers.Update(source, body.Outage, body.FailNext, body.LatencyMs) is { } settings ? Results.Ok(settings) : Results.NotFound();
        });

        api.MapPost("/reset", async (IUnderwritingStore store, IProviderControls providers, ILoggerFactory logs, CancellationToken ct) =>
        {
            providers.Clear();
            await store.Reset(ct);
            logs.CreateLogger("Demo").LogWarning("Demo data reset");
            return Results.Ok();
        });
    }

    static string? Reviewer(HttpRequest http, ApiOptions options)
    {
        var name = http.Headers[ReviewerHeader].ToString();
        return options.Reviewers.Contains(name, StringComparer.Ordinal) ? name : null;
    }

    static async ValueTask<object?> ReviewerUnlessDemo(EndpointFilterInvocationContext context, EndpointFilterDelegate next)
    {
        var options = context.HttpContext.RequestServices.GetRequiredService<ApiOptions>();
        return options.Demo || Reviewer(context.HttpContext.Request, options) is not null ? await next(context) : UnknownReviewer();
    }

    static async ValueTask<object?> BusinessErrors(EndpointFilterInvocationContext context, EndpointFilterDelegate next)
    {
        try
        {
            return await next(context);
        }
        catch (ReviewRuleException e)
        {
            var status = e.Code switch
            {
                ReviewService.NotFound => StatusCodes.Status404NotFound,
                ReviewWorkflow.InvalidReason or ReviewWorkflow.InvalidReasonCodes => StatusCodes.Status400BadRequest,
                _ => StatusCodes.Status409Conflict,
            };
            return Error(status, e.Code, e.Message);
        }
        catch (IdempotencyConflictException e)
        {
            return Error(StatusCodes.Status409Conflict, "idempotency_key_reuse", e.Message);
        }
        catch (DemoCapException e)
        {
            return Error(StatusCodes.Status429TooManyRequests, "demo_cap", e.Message);
        }
        catch (StoreBusyException e)
        {
            context.HttpContext.Response.Headers.RetryAfter = "5";
            return Error(StatusCodes.Status503ServiceUnavailable, "busy", e.Message);
        }
    }

    static IResult Error(int status, string code, string message) => Results.Json(new { code, message }, statusCode: status);

    static IResult UnknownReviewer() => Error(StatusCodes.Status401Unauthorized, "unknown_reviewer", $"Send {ReviewerHeader} with a known reviewer");

    static IResult BadRequest(string detail) => Results.Problem(detail, statusCode: StatusCodes.Status400BadRequest);

    static IResult BadKey() => BadRequest($"{KeyHeader} must be 8 to 100 characters of A-Z, a-z, 0-9, _ or -");
}
