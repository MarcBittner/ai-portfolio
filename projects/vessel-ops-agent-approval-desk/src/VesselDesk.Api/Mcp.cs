using System.Text.Json;

namespace VesselDesk;

public static class Mcp
{
    public static Dictionary<string, object?> Handle(Store s, User u, JsonElement req)
    {
        object? id = req.TryGetProperty("id", out var idEl) ? idEl.Clone() : null;
        var method = req.TryGetProperty("method", out var m) && m.ValueKind == JsonValueKind.String ? m.GetString() : null;
        Dictionary<string, object?> Ok(object result) => new() { ["jsonrpc"] = "2.0", ["id"] = id, ["result"] = result };
        Dictionary<string, object?> Err(int code, string msg) => new() { ["jsonrpc"] = "2.0", ["id"] = id, ["error"] = new { code, message = msg } };

        switch (method)
        {
            case "initialize":
                return Ok(new
                {
                    protocolVersion = "2024-11-05",
                    capabilities = new { tools = new { } },
                    serverInfo = new { name = "vessel-desk", version = "0.1" },
                });
            case "tools/list":
                return Ok(new
                {
                    tools = Tools.Defs.Select(d => new
                    {
                        name = d.Name,
                        description = d.Description,
                        inputSchema = new
                        {
                            type = "object",
                            properties = d.Required.Concat(d.Optional).ToDictionary(name => name, _ => new { type = "string" }),
                            required = d.Required,
                        },
                    }),
                });
            case "tools/call":
                if (!req.TryGetProperty("params", out var p) || !p.TryGetProperty("name", out var n) || n.ValueKind != JsonValueKind.String)
                    return Err(-32602, "params.name is required");
                var args = new Dictionary<string, string>();
                if (p.TryGetProperty("arguments", out var a) && a.ValueKind == JsonValueKind.Object)
                    foreach (var kv in a.EnumerateObject())
                        args[kv.Name] = kv.Value.ValueKind == JsonValueKind.String ? kv.Value.GetString() ?? "" : kv.Value.ToString();
                var r = Tools.Call(s, u, n.GetString()!, args);
                return Ok(new { content = new[] { new { type = "text", text = r.Summary } }, isError = !r.Ok });
            default:
                return Err(-32601, "method not found");
        }
    }
}
