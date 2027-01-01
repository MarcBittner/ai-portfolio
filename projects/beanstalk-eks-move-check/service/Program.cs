using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Nodes;

// One program stands for three made-up lending services; the argument picks one.
// Everything else it knows comes from environment variables and the files it can see.
var kind = args.Length > 0 ? args[0] : "loan-docs";
var builder = WebApplication.CreateSlimBuilder();
builder.Logging.ClearProviders();
var app = builder.Build();
var config = app.Configuration;

// The runner gives each copy its own root folder, so two copies never share a disk.
var root = Environment.GetEnvironmentVariable("SANDBOX_ROOT") ?? "";
string OnDisk(string path) => root + path;

IResult Json(JsonObject body, int status = 200) =>
    Results.Text(body.ToJsonString(), "application/json", Encoding.UTF8, status);

string? Fingerprint(string? secret) => string.IsNullOrEmpty(secret)
    ? null
    : Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(secret)))[..8].ToLowerInvariant();

bool QueueUrl(string? v) => Uri.TryCreate(v, UriKind.Absolute, out var u)
    && u.Scheme == "https" && u.Host.StartsWith("sqs.") && u.Host.EndsWith(".amazonaws.com");

bool TopicArn(string? v) => v is not null && v.StartsWith("arn:aws:sns:") && v.Split(':').Length == 6;

bool Store(string? folder, byte[] bytes)
{
    if (string.IsNullOrEmpty(folder) || !Directory.Exists(OnDisk(folder))) return false;
    File.WriteAllBytes(Path.Combine(OnDisk(folder), Guid.NewGuid().ToString("N")), bytes);
    return true;
}

async Task<byte[]> Body(HttpRequest request)
{
    using var buffer = new MemoryStream();
    await request.Body.CopyToAsync(buffer);
    return buffer.ToArray();
}

app.MapGet("/health/live", () => Json(new JsonObject { ["status"] = "live" }));
app.MapGet("/account", () => Results.Redirect("/login"));

bool DatabaseReady() => new[] { "RDS_HOSTNAME", "RDS_PORT", "RDS_USERNAME", "RDS_PASSWORD" }
    .All(name => !string.IsNullOrEmpty(config[name]));

app.MapGet("/health/ready", () => kind == "payoff-quote" && !DatabaseReady()
    ? Json(new JsonObject { ["status"] = "database not configured" }, 503)
    : Json(new JsonObject { ["status"] = "ready" }));

if (kind == "loan-docs")
{
    app.MapPost("/api/documents", async (HttpRequest request) =>
    {
        // The document store is a stand-in: the bytes are counted and dropped.
        var bytes = await Body(request);
        return Json(new JsonObject { ["stored"] = true, ["bytes"] = bytes.Length }, 201);
    });
    app.MapPost("/api/page-previews", async (HttpRequest request) =>
        Store(config["Lending:PreviewDir"], await Body(request))
            ? Json(new JsonObject { ["preview"] = true }, 201)
            : Json(new JsonObject { ["error"] = "The preview has nowhere to be written" }, 500));
    // The queue is a stand-in: the program checks that it was handed a queue address and sends nothing.
    app.MapPost("/api/scan-requests", () =>
        Json(new JsonObject { ["queuedForScan"] = QueueUrl(config["Lending:ScanQueueUrl"]) }, 202));
    app.MapGet("/api/info", () => Json(new JsonObject
    {
        ["branch"] = config["Lending:Branch"],
        ["maxFilesPerLoan"] = config["Lending:MaxFilesPerLoan"],
        ["banner"] = config["Lending:Banner"],
        ["environment"] = app.Environment.EnvironmentName,
        ["scanKeyFingerprint"] = Fingerprint(config["Lending:ScanApiKey"]),
    }));
}

if (kind == "payoff-quote")
{
    app.MapGet("/api/payoff-date", (DateTimeOffset at) =>
    {
        var local = TimeZoneInfo.ConvertTime(at, TimeZoneInfo.Local);
        var days = int.TryParse(config["Payoff:GoodForDays"], out var n) ? n : 0;
        return Json(new JsonObject
        {
            ["quoteDate"] = local.ToString("yyyy-MM-dd"),
            ["goodThrough"] = local.AddDays(days).ToString("yyyy-MM-dd"),
        });
    });
    app.MapGet("/api/quote", (string loan) => DatabaseReady()
        ? Json(new JsonObject
        {
            ["loan"] = loan,
            ["payoff"] = "248,310.55",
            ["lender"] = config["Payoff:Lender"],
            ["passwordFingerprint"] = Fingerprint(config["RDS_PASSWORD"]),
        })
        : Json(new JsonObject { ["error"] = "No database to ask" }, 503));
    app.MapGet("/quote-page", () => Results.Text("<h1>Your payoff quote</h1>", "text/html"));
    app.MapGet("/api/info", () => Json(new JsonObject
    {
        ["banner"] = config["Payoff:Banner"],
        ["environment"] = app.Environment.EnvironmentName,
    }));
}

if (kind == "rate-import")
{
    var ratesAsOf = "2027-01-13";
    app.MapGet("/api/rates", () => Json(new JsonObject { ["ratesAsOf"] = ratesAsOf }));
    app.MapPost("/api/scheduled-import", () =>
    {
        ratesAsOf = "2027-01-14";
        return Json(new JsonObject { ["imported"] = true });
    });
    app.MapPost("/api/rate-sheets", async (HttpRequest request) =>
    {
        var bytes = await Body(request);
        return Store(config["Rates:ArchiveDir"], bytes)
            ? Json(new JsonObject { ["archived"] = true }, 201)
            : Json(new JsonObject { ["error"] = "The rate sheet could not be archived" }, 500);
    });
    app.MapPost("/api/alerts/test", () =>
        Json(new JsonObject { ["alertSent"] = TopicArn(config["Rates:AlertTopicArn"]) }));
    app.MapGet("/api/info", () => Json(new JsonObject
    {
        ["feedUser"] = config["Rates:FeedUser"],
        ["banner"] = config["Rates:Banner"],
        ["environment"] = app.Environment.EnvironmentName,
        ["feedPasswordFingerprint"] = Fingerprint(config["Rates:FeedPassword"]),
    }));
}

app.Run();
