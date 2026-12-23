using System.Net;
using System.Net.Http.Json;
using System.Text;
using System.Text.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using Xunit;

public class ApiTests(WebApplicationFactory<Program> factory) : IClassFixture<WebApplicationFactory<Program>>, IAsyncLifetime
{
    readonly HttpClient _http = factory.CreateClient();

    public async Task InitializeAsync() => (await _http.PostAsync("/api/reset", null)).EnsureSuccessStatusCode();
    public Task DisposeAsync() => Task.CompletedTask;

    async Task<JsonElement> Get(string path) => await _http.GetFromJsonAsync<JsonElement>(path);

    [Fact]
    public async Task A_timed_out_registration_is_retried_without_registering_twice()
    {
        var body = new { siteId = 3, program = "PJM-CAP", committedKw = 1000 };
        Assert.Equal(HttpStatusCode.UnprocessableEntity, (await _http.PostAsJsonAsync("/api/enrollments", body)).StatusCode);
        (await _http.PostAsync("/api/sites/3/permit", null)).EnsureSuccessStatusCode();
        Assert.Equal(HttpStatusCode.FailedDependency, (await _http.PostAsJsonAsync("/api/enrollments", body)).StatusCode);
        (await _http.PostAsJsonAsync("/api/enrollments", body)).EnsureSuccessStatusCode();
        Assert.Equal(HttpStatusCode.Conflict, (await _http.PostAsJsonAsync("/api/enrollments", body)).StatusCode);
        var rows = (await Get("/api/enrollment")).GetProperty("enrollments").EnumerateArray()
            .Count(e => e.GetProperty("siteId").GetInt32() == 3);
        Assert.Equal(1, rows);
        (await _http.PostAsync("/api/settlement/run", null)).EnsureSuccessStatusCode();
        Assert.Equal(3, (await Get("/api/settlement")).GetProperty("lines").GetArrayLength());
    }

    [Fact]
    public async Task An_outage_creates_a_shortfall_until_it_is_declared()
    {
        (await _http.PostAsJsonAsync("/api/outages", new { siteId = 2, kw = 200, reason = "Inverter fault" })).EnsureSuccessStatusCode();
        var battery = (await Get("/api/availability")).GetProperty("positions").EnumerateArray().Single(p => p.GetProperty("siteId").GetInt32() == 2);
        Assert.Equal(280, battery.GetProperty("availableKw").GetInt32());
        Assert.Equal(170, battery.GetProperty("shortfallKw").GetInt32());
        Assert.Equal(450, battery.GetProperty("declaredKw").GetInt32());
        (await _http.PostAsJsonAsync("/api/declarations", new { program = "PJM-CAP" })).EnsureSuccessStatusCode();
        battery = (await Get("/api/availability")).GetProperty("positions").EnumerateArray().Single(p => p.GetProperty("siteId").GetInt32() == 2);
        Assert.Equal(280, battery.GetProperty("declaredKw").GetInt32());
    }

    [Fact]
    public async Task Settlement_holds_missing_data_and_explains_the_statement_difference()
    {
        async Task<Dictionary<int, JsonElement>> Run()
        {
            (await _http.PostAsync("/api/settlement/run", null)).EnsureSuccessStatusCode();
            return (await Get("/api/settlement")).GetProperty("lines").EnumerateArray().ToDictionary(l => l.GetProperty("siteId").GetInt32());
        }
        string Finding(JsonElement l) => l.GetProperty("finding").GetString()!;

        var first = await Run();
        Assert.StartsWith("Matches", Finding(first[1]));
        Assert.StartsWith("Held", Finding(first[2]));
        Assert.Contains("8 Jul event day", Finding(first[4]));
        Assert.True(first[4].GetProperty("difference").GetDecimal() < -1);

        var csv = (await Get("/api/settlement")).GetProperty("sampleCsv").GetString()!;
        (await _http.PostAsync("/api/meter-readings", new StringContent(csv, Encoding.UTF8, "text/csv"))).EnsureSuccessStatusCode();
        Assert.StartsWith("Matches", Finding((await Run())[2]));
    }
}
