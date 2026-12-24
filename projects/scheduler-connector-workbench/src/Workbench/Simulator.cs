using System.Net;
using System.Text;
using System.Text.Json.Nodes;

namespace Workbench;

public static class Faults
{
    public static readonly IReadOnlyDictionary<string, string> All = new Dictionary<string, string>
    {
        ["none"] = "Nothing goes wrong",
        ["lost_reply"] = "The reply to the submit is lost",
        ["throttled"] = "The system is busy (429 twice)",
        ["token_expired"] = "The sign-in token expires mid-run",
        ["job_fails"] = "The job fails on the target",
        ["job_hangs"] = "The job never finishes",
        ["rows_rejected"] = "Some rows are rejected",
        ["new_state"] = "The system returns a state nobody mapped"
    };
}

public sealed class Clock
{
    public int Seconds { get; private set; }
    public void Wait(int seconds) => Seconds += seconds;
}

/// <summary>Stands in for the four target systems. It answers real HTTP requests in memory, with each system's duplicate rule.</summary>
public sealed class Simulator(string system, string fault, Clock clock) : HttpMessageHandler
{
    public const int JobSeconds = 240, RowsPerRun = 12_480;

    private sealed class Run(string id, string key, int start)
    {
        public string Id { get; } = id;
        public string Key { get; } = key;
        public int Start { get; } = start;
        public bool Cancelled { get; set; }
    }

    private readonly List<Run> runs = [];
    private int submits, statusCalls;

    public int Runs => runs.Count;
    public bool AnyRunning => runs.Any(r => !r.Cancelled && (fault == "job_hangs" || clock.Seconds - r.Start < JobSeconds));
    public int RowsLoaded => fault is "job_fails" ? 0 : runs.Count(r => !r.Cancelled && fault != "job_hangs") * (fault == "rows_rejected" ? RowsPerRun - 37 : RowsPerRun);

    protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken ct)
    {
        var path = request.RequestUri!.AbsolutePath;
        var query = System.Web.HttpUtility.ParseQueryString(request.RequestUri.Query);
        var body = request.Content is null ? null : JsonNode.Parse(await request.Content.ReadAsStringAsync(ct));
        var cancel = path.EndsWith("/cancel") || request.Method == HttpMethod.Patch;
        var submit = !cancel && request.Method == HttpMethod.Post;

        if (cancel)
        {
            var id = body?["run_id"]?.GetValue<string>() ?? path.Replace("/cancel", "").Split('/')[^1];
            foreach (var r in runs.Where(r => r.Id == id)) r.Cancelled = true;
            return Json(HttpStatusCode.OK, new JsonObject());
        }
        if (submit) return Submit(body!, query["requestId"]);
        if (query["reference"] is { } reference)
        {
            var found = runs.FirstOrDefault(r => r.Key == reference);
            return Json(HttpStatusCode.OK, new JsonObject { ["requestId"] = found?.Id });
        }

        if (fault == "token_expired" && ++statusCalls == 3) return Json(HttpStatusCode.Unauthorized, new JsonObject { ["message"] = "token expired" });
        var handle = query["run_id"] ?? path.Split('/')[^1];
        var run = runs.First(r => r.Id == handle);
        return Json(HttpStatusCode.OK, Describe(run));
    }

    private HttpResponseMessage Submit(JsonNode body, string? requestId)
    {
        if (fault == "throttled" && ++submits <= 2) return Json(HttpStatusCode.TooManyRequests, new JsonObject { ["message"] = "rate limit" });
        var key = requestId ?? body["idempotency_token"]?.GetValue<string>() ?? body["dag_run_id"]?.GetValue<string>() ?? body["reference"]?.GetValue<string>() ?? "";
        var existing = runs.FirstOrDefault(r => r.Key == key);
        if (existing is not null && system == "airflow") return Json(HttpStatusCode.Conflict, new JsonObject { ["dag_run_id"] = existing.Id });
        var run = existing is not null && system != "erp" ? existing : null;
        if (run is null)
        {
            var id = system == "airflow" && runs.All(r => r.Id != key) ? key : $"{system[..2]}-{1001 + runs.Count}";
            runs.Add(run = new Run(id, key, clock.Seconds));
            if (fault == "lost_reply" && runs.Count == 1) throw new HttpRequestException("connection reset before the reply arrived");
        }
        return Json(HttpStatusCode.OK, new JsonObject
        {
            ["statementHandle"] = run.Id, ["run_id"] = run.Id, ["dag_run_id"] = run.Id, ["requestId"] = run.Id
        });
    }

    private JsonObject Describe(Run run)
    {
        var elapsed = clock.Seconds - run.Start;
        var done = !run.Cancelled && fault != "job_hangs" && elapsed >= JobSeconds;
        var failed = run.Cancelled || (done && fault == "job_fails");
        var partial = done && fault == "rows_rejected";
        var odd = fault == "new_state" && elapsed >= 60;
        return system switch
        {
            "snowflake" => new JsonObject { ["code"] = odd ? "399999" : failed ? "000630" : done ? "090001" : "333334", ["rowsRejected"] = partial ? 37 : 0 },
            "databricks" => new JsonObject
            {
                ["state"] = new JsonObject
                {
                    ["life_cycle_state"] = odd ? "WAITING_FOR_RETRY" : done || failed ? "TERMINATED" : "RUNNING",
                    ["result_state"] = failed ? "FAILED" : partial ? "SUCCESS_WITH_FAILURES" : done ? "SUCCESS" : null
                }
            },
            // Airflow's run states have no "partial"; a rejected row shows as success.
            "airflow" => new JsonObject { ["state"] = odd ? "deferred" : failed ? "failed" : done ? "success" : "running" },
            _ => new JsonObject { ["phase"] = odd ? "PAUSED" : failed ? "ERROR" : partial ? "WARNING" : done ? "SUCCEEDED" : "RUNNING" }
        };
    }

    private static HttpResponseMessage Json(HttpStatusCode code, JsonNode body) =>
        new(code) { Content = new StringContent(body.ToJsonString(), Encoding.UTF8, "application/json") };
}
