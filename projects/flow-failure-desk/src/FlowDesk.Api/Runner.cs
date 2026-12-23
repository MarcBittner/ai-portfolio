using System.Text.Json.Nodes;
using System.Text.RegularExpressions;

namespace FlowDesk;

public sealed record FailedRun(string Id, string When, Dictionary<string, string> Trigger, string[] AlreadyCreated);

public sealed record FlowError(string Action, int Status, string Code, string Message);

public sealed record Step(string Action, string Status, string Detail);

public sealed record RunResult(string RunId, bool Succeeded, int Duplicates, FlowError? Error, List<Step> Steps);

/// <summary>Executes a cloud flow definition (triggers, actions, runAfter, retryPolicy) against a simulated environment.</summary>
public static partial class Runner
{
    public static RunResult Run(JsonObject definition, Tenant tenant, FailedRun run)
    {
        var steps = new List<Step>();
        var status = new Dictionary<string, string>();
        var handled = new HashSet<string>();
        FlowError? firstError = null;
        var duplicates = 0;

        foreach (var (name, node) in definition["actions"]!.AsObject())
        {
            var action = node!.AsObject();
            var after = action["runAfter"]?.AsObject() ?? new JsonObject();
            var ready = after.All(dep => dep.Value!.AsArray().Any(s => (string?)s == status.GetValueOrDefault(dep.Key)));
            if (!ready)
            {
                status[name] = "Skipped";
                steps.Add(new(name, "Skipped", "An earlier step did not end the way this one waits for."));
                continue;
            }
            foreach (var dep in after)
                if (status.GetValueOrDefault(dep.Key) == "Failed") handled.Add(dep.Key);

            var (error, detail, duplicate) = Call(name, action, tenant, run);
            if (duplicate) duplicates++;
            status[name] = error is null ? "Succeeded" : "Failed";
            steps.Add(new(name, status[name], error?.Message ?? detail));
            firstError ??= error;
        }

        var ok = status.Where(s => s.Value == "Failed").All(s => handled.Contains(s.Key));
        return new(run.Id, ok, duplicates, ok ? null : firstError, steps);
    }

    private static (FlowError?, string, bool) Call(string name, JsonObject action, Tenant tenant, FailedRun run)
    {
        var inputs = action["inputs"]!.AsObject();
        if ((string?)action["type"] == "Response")
            return (null, $"Replied to the agent: {Resolve((string)inputs["body"]!, run)}", false);

        var api = (string)inputs["host"]!["connectionName"]!;
        var operation = (string)inputs["host"]!["operationId"]!;
        var parameters = inputs["parameters"]!.AsObject()
            .ToDictionary(p => p.Key, p => Resolve((string)p.Value!, run));
        FlowError Fail(int status, string code, string message) => new(name, status, code, message);

        if (tenant.Connections[api].Expired)
            return (Fail(401, "ConnectionAuthorizationFailed",
                $"The connection for {api}, signed in as {tenant.Connections[api].Account}, has expired."), "", false);

        switch (operation)
        {
            case "CreateRecord" or "UpsertRecord":
                var table = parameters["entityName"];
                if (!tenant.RolePrivileges.Contains($"prvCreate{table}"))
                    return (Fail(403, "0x80040220",
                        $"Principal {tenant.Connections[api].Account} is missing prvCreate{table} privilege."), "", false);
                var exists = run.AlreadyCreated.Contains(name);
                if (operation == "UpsertRecord")
                    return (null, exists ? $"Updated the existing row in {table}." : $"Added a row to {table}.", false);
                return (null, exists ? $"Added a SECOND row to {table}: this run had already written one." : $"Added a row to {table}.", exists);

            case "PostItem":
                var list = parameters["table"];
                var unknown = parameters.Keys.Where(k => k.StartsWith("item/"))
                    .Select(k => k[5..]).FirstOrDefault(c => !tenant.ListColumns[list].Contains(c));
                return unknown is null
                    ? (null, $"Added an item to the {list} list.", false)
                    : (Fail(400, "OpenApiOperationParameterValidationFailed",
                        $"The parameter 'item/{unknown}' is not a column of list '{list}'."), "", false);

            case "PostInvoice":
                var policy = inputs["retryPolicy"]?.AsObject();
                var retries = (string?)policy?["type"] == "exponential" ? (int)policy!["count"]! : 0;
                return retries >= tenant.ThrottledAttempts
                    ? (null, $"Accounting accepted invoice {parameters["invoiceNumber"]} after {tenant.ThrottledAttempts} retries.", false)
                    : (Fail(429, "TooManyRequests", "Rate limit is exceeded. Try again in 20 seconds."), "", false);

            case "GetOrder":
                var order = parameters["orderNumber"];
                return tenant.Orders.Contains(order)
                    ? (null, $"Found order {order}.", false)
                    : (Fail(404, "NotFound", $"No order with number '{order}'."), "", false);

            default:
                return (null, "Done.", false);
        }
    }

    public static string Resolve(string value, FailedRun run) =>
        TriggerField().Replace(value, m => run.Trigger.GetValueOrDefault(m.Groups[1].Value, ""));

    [GeneratedRegex(@"@\{triggerBody\(\)\?\['([^']+)'\]\}")]
    private static partial Regex TriggerField();
}
