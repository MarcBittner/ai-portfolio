using System.Net.Http.Json;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace Workbench;

/// <summary>Everything that differs between target systems. Retries, keys, timeouts and exit codes live in the engine.</summary>
public abstract record Connector(string Id, string Name, string KeyNote)
{
    public abstract HttpRequestMessage Submit(Settings s, string key);
    public abstract string? Handle(JsonNode body);
    public abstract HttpRequestMessage Status(string handle);
    public abstract RemoteState State(JsonNode body);
    public abstract HttpRequestMessage Cancel(string handle);

    /// <summary>Only for systems with no request key: search for an earlier run before sending again.</summary>
    public virtual HttpRequestMessage? Find(string key) => null;

    protected static HttpRequestMessage Post(string path, object body) => new(HttpMethod.Post, path) { Content = JsonContent.Create(body) };
    protected static HttpRequestMessage Get(string path) => new(HttpMethod.Get, path);
    protected static string? Text(JsonNode? node) => node?.GetValueKind() == JsonValueKind.String ? node.GetValue<string>() : node?.ToJsonString();

    public static readonly IReadOnlyList<Connector> All = [new Snowflake(), new Databricks(), new Airflow(), new ErpBatch()];
    public static Connector Get_(string id) => All.FirstOrDefault(c => c.Id == id) ?? throw new ArgumentException($"Unknown system: {id}");
}

public sealed record Snowflake() : Connector("snowflake", "Snowflake statement", "requestId on the SQL API: a resend returns the first statement")
{
    public override HttpRequestMessage Submit(Settings s, string key) =>
        Post($"/api/v2/statements?requestId={key}&retry=true", new { statement = $"CALL {s.Target}()", timeout = s.TimeoutMinutes * 60 });
    public override string? Handle(JsonNode b) => Text(b["statementHandle"]);
    public override HttpRequestMessage Status(string h) => Get($"/api/v2/statements/{h}");
    public override RemoteState State(JsonNode b) => Text(b["code"]) switch
    {
        "333334" => RemoteState.Running,
        "090001" => (b["rowsRejected"]?.GetValue<int>() ?? 0) > 0 ? RemoteState.Partial : RemoteState.Succeeded,
        "000630" or "100183" => RemoteState.Failed,
        _ => RemoteState.Unknown
    };
    public override HttpRequestMessage Cancel(string h) => Post($"/api/v2/statements/{h}/cancel", new { });
}

public sealed record Databricks() : Connector("databricks", "Databricks job run", "idempotency_token on run-now: a resend returns the first run_id")
{
    public override HttpRequestMessage Submit(Settings s, string key) =>
        Post("/api/2.1/jobs/run-now", new { job_id = s.Target.Replace("job ", ""), idempotency_token = key });
    public override string? Handle(JsonNode b) => Text(b["run_id"]);
    public override HttpRequestMessage Status(string h) => Get($"/api/2.1/jobs/runs/get?run_id={h}");
    public override RemoteState State(JsonNode b) => (Text(b["state"]?["life_cycle_state"]), Text(b["state"]?["result_state"])) switch
    {
        ("PENDING", _) => RemoteState.Queued,
        ("RUNNING" or "TERMINATING", _) => RemoteState.Running,
        ("TERMINATED", "SUCCESS") => RemoteState.Succeeded,
        ("TERMINATED", "SUCCESS_WITH_FAILURES") => RemoteState.Partial,
        ("TERMINATED" or "INTERNAL_ERROR", _) => RemoteState.Failed,
        _ => RemoteState.Unknown
    };
    public override HttpRequestMessage Cancel(string h) => Post("/api/2.1/jobs/runs/cancel", new { run_id = h });
}

public sealed record Airflow() : Connector("airflow", "Airflow DAG run", "dag_run_id chosen by us: a resend gets 409, which means it already exists")
{
    public override HttpRequestMessage Submit(Settings s, string key) => Post($"/api/v1/dags/{Uri.EscapeDataString(s.Target)}/dagRuns", new { dag_run_id = key });
    public override string? Handle(JsonNode b) => Text(b["dag_run_id"]);
    public override HttpRequestMessage Status(string h) => Get($"/api/v1/dags/_/dagRuns/{h}");
    public override RemoteState State(JsonNode b) => Text(b["state"]) switch
    {
        "queued" => RemoteState.Queued,
        "running" => RemoteState.Running,
        "success" => RemoteState.Succeeded,
        "failed" => RemoteState.Failed,
        _ => RemoteState.Unknown
    };
    public override HttpRequestMessage Cancel(string h) => new(HttpMethod.Patch, $"/api/v1/dags/_/dagRuns/{h}") { Content = JsonContent.Create(new { state = "failed" }) };
}

public sealed record ErpBatch() : Connector("erp", "ERP batch process", "no request key: search by our reference before sending again")
{
    public override HttpRequestMessage Submit(Settings s, string key) => Post("/erp/processes", new { process = s.Target, reference = key });
    public override string? Handle(JsonNode b) => Text(b["requestId"]);
    public override HttpRequestMessage Status(string h) => Get($"/erp/processes/{h}");
    public override HttpRequestMessage? Find(string key) => Get($"/erp/processes?reference={key}");
    public override RemoteState State(JsonNode b) => Text(b["phase"]) switch
    {
        "PENDING" => RemoteState.Queued,
        "RUNNING" => RemoteState.Running,
        "SUCCEEDED" => RemoteState.Succeeded,
        "WARNING" => RemoteState.Partial,
        "ERROR" => RemoteState.Failed,
        _ => RemoteState.Unknown
    };
    public override HttpRequestMessage Cancel(string h) => Post($"/erp/processes/{h}/cancel", new { });
}
