using System.Text.Json;
using System.Text.Json.Nodes;

namespace UpfitInventory.Api;

/// <summary>Read-only Model Context Protocol tools, so a coding or sales agent asks the same rules the API uses.</summary>
public static class Mcp
{
    private static readonly object[] Tools =
    [
        new
        {
            name = "find_trucks",
            description = "Trucks, ready or buildable, with this body type and at least this payload.",
            inputSchema = new
            {
                type = "object",
                properties = new { bodyType = new { type = "string" }, minPayloadLb = new { type = "integer" } },
                required = new[] { "bodyType" },
            },
        },
        new
        {
            name = "check_fit",
            description = "Whether a body fits a chassis, with the payload and the reasons.",
            inputSchema = new
            {
                type = "object",
                properties = new { stock = new { type = "string" }, bodyCode = new { type = "string" } },
                required = new[] { "stock", "bodyCode" },
            },
        },
    ];

    public static void MapMcp(this WebApplication app) => app.MapPost("/mcp", async (JsonObject request, Search search, IStore store) =>
    {
        var id = request["id"]?.DeepClone();
        if (id is null) return Results.Accepted();
        IResult Reply(object result) => Results.Json(new { jsonrpc = "2.0", id, result });
        IResult Error(int code, string message) => Results.Json(new { jsonrpc = "2.0", id, error = new { code, message } });
        try
        {
            switch (request["method"]?.GetValue<string>())
            {
                case "initialize":
                    return Reply(new
                    {
                        protocolVersion = "2025-06-18",
                        capabilities = new { tools = new { } },
                        serverInfo = new { name = "upfit-inventory", version = "1.0" },
                    });
                case "tools/list":
                    return Reply(new { tools = Tools });
                case "tools/call":
                    var call = request["params"]!.AsObject();
                    var args = call["arguments"]!.AsObject();
                    object answer;
                    if (call["name"]?.GetValue<string>() == "find_trucks")
                    {
                        answer = await search.Find(args["bodyType"]!.GetValue<string>(), args["minPayloadLb"]?.GetValue<int>() ?? 0);
                    }
                    else if (call["name"]?.GetValue<string>() == "check_fit")
                    {
                        var truck = (await store.Trucks()).FirstOrDefault(t => t.Chassis.Stock == args["stock"]!.GetValue<string>());
                        var body = Catalog.Body(args["bodyCode"]!.GetValue<string>());
                        if (truck is null || body is null) return Error(-32602, "Unknown stock number or body code");
                        answer = FitRules.Check(truck.Chassis, body, 0);
                    }
                    else return Error(-32602, "Unknown tool");
                    var text = JsonSerializer.Serialize(answer, answer.GetType(), new JsonSerializerOptions(JsonSerializerDefaults.Web));
                    return Reply(new { content = new[] { new { type = "text", text } } });
                default:
                    return Error(-32601, "Method not found");
            }
        }
        catch (Exception e) when (e is NullReferenceException or InvalidOperationException or FormatException or ArgumentException)
        {
            return Error(-32602, "Invalid parameters");
        }
    });
}
