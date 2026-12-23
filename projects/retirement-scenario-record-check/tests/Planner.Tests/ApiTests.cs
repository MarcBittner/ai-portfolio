using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using Xunit;

namespace Planner.Tests;

public class ApiTests(WebApplicationFactory<Program> factory) : IClassFixture<WebApplicationFactory<Program>>
{
    private static string In(int years) => DateTime.UtcNow.AddYears(years).ToString("yyyy-MM-dd");

    [Fact]
    public async Task Filing_is_refused_until_the_record_items_are_closed()
    {
        var client = factory.CreateClient();
        (await client.PostAsync("/api/reset", null)).EnsureSuccessStatusCode();
        var scenario = new { date = In(6), survivor = "Full" };

        var refused = await client.PostAsJsonAsync("/api/employees/100417/filing", scenario);
        Assert.Equal(HttpStatusCode.Conflict, refused.StatusCode);

        var view = await client.GetFromJsonAsync<JsonElement>("/api/employees/100417");
        foreach (var finding in view.GetProperty("findings").EnumerateArray())
            (await client.PutAsync($"/api/employees/100417/corrections/{finding.GetProperty("id").GetString()}", null))
                .EnsureSuccessStatusCode();

        var filed = await client.PostAsJsonAsync("/api/employees/100417/filing", scenario);
        filed.EnsureSuccessStatusCode();
        Assert.Equal("SF 3107", (await filed.Content.ReadFromJsonAsync<JsonElement>()).GetProperty("form").GetString());
        (await client.PostAsync("/api/reset", null)).EnsureSuccessStatusCode();
    }

    [Fact]
    public async Task Bad_input_is_refused()
    {
        var client = factory.CreateClient();
        var past = new { scenarios = new[] { new { date = "2001-01-01", survivor = "None" } } };
        Assert.Equal(HttpStatusCode.BadRequest, (await client.PostAsJsonAsync("/api/employees/100417/estimates", past)).StatusCode);
        var many = new { scenarios = Enumerable.Repeat(new { date = In(2), survivor = "None" }, 4) };
        Assert.Equal(HttpStatusCode.BadRequest, (await client.PostAsJsonAsync("/api/employees/100417/estimates", many)).StatusCode);
        Assert.Equal(HttpStatusCode.NotFound, (await client.GetAsync("/api/employees/nope")).StatusCode);
        Assert.Equal(HttpStatusCode.NotFound, (await client.PutAsync("/api/employees/100417/corrections/nope", null)).StatusCode);
    }
}
