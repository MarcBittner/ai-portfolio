namespace WeatherGateway;

public static class OpenApi
{
    public static object Describe(ApiVersion api) => new
    {
        openapi = "3.0.3",
        info = new { title = "Site weather API", version = api.Version },
        paths = api.Operations.ToDictionary(
            o => o switch { "sites" => $"/api/{api.Version}/sites", "forecast" => $"/api/{api.Version}/forecasts/{{siteId}}", _ => $"/api/{api.Version}/observations/{{siteId}}" },
            o => new
            {
                get = new
                {
                    summary = o switch { "sites" => "Sites with forecasts", "forecast" => "Next 24 hours for a site", _ => "Radar rain against forecast, last 6 hours" },
                    deprecated = api.Deprecated,
                    parameters = Parameters(api.Version, o),
                    responses = new Dictionary<string, object>
                    {
                        ["200"] = new { description = "OK" },
                        ["401"] = new { description = "Missing or unknown subscription key" },
                        ["403"] = new { description = "Product does not include this operation" },
                        ["404"] = new { description = "Unknown site" },
                        ["429"] = new { description = "Rate limit reached, see Retry-After" },
                    },
                },
            }),
        components = new { securitySchemes = new { subscriptionKey = new { type = "apiKey", @in = "header", name = Gateway.KeyHeader } } },
        security = new[] { new Dictionary<string, string[]> { ["subscriptionKey"] = [] } },
    };

    private static List<object> Parameters(string version, string operation)
    {
        var list = new List<object>();
        if (operation != "sites") list.Add(new { name = "siteId", @in = "path", required = true, schema = new { type = "string" } });
        if (version == "v2" && operation == "forecast")
        {
            list.Add(new { name = "limit", @in = "query", required = false, schema = new { type = "integer", minimum = 1, maximum = 24 } });
            list.Add(new { name = "offset", @in = "query", required = false, schema = new { type = "integer", minimum = 0 } });
        }
        return list;
    }
}
