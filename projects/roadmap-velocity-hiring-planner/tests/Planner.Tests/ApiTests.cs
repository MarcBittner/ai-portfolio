using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Mvc.Testing;

namespace Planner.Tests;

public class ApiTests(WebApplicationFactory<Program> factory) : IClassFixture<WebApplicationFactory<Program>>
{
    static async Task<JsonElement> Read(HttpResponseMessage response)
    {
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<JsonElement>();
    }

    static string Status(JsonElement board, int id) =>
        board.GetProperty("items").EnumerateArray().Single(i => i.GetProperty("id").GetInt32() == id).GetProperty("status").GetString()!;

    [Fact]
    public async Task A_change_is_saved_and_the_next_report_says_what_moved()
    {
        var http = factory.CreateClient();
        var start = await Read(await http.PostAsync("/api/reset", null));
        Assert.Equal("Will miss", Status(start, 4));

        await Read(await http.PostAsync("/api/report", null));
        var option = start.GetProperty("options")[0].GetProperty("change");
        await Read(await http.PostAsJsonAsync("/api/plan", option));
        var after = await Read(await http.GetAsync("/api/board"));

        Assert.NotEqual(start.GetProperty("summary").ToString(), after.GetProperty("summary").ToString());
        Assert.Contains("Changed since the last report:", after.GetProperty("report").GetString());

        var reset = await Read(await http.PostAsync("/api/reset", null));
        Assert.Equal(start.GetProperty("summary").ToString(), reset.GetProperty("summary").ToString());
        Assert.Equal(JsonValueKind.Null, reset.GetProperty("lastSent").ValueKind);
    }

    [Fact]
    public async Task A_bad_change_is_refused_with_a_reason()
    {
        var response = await factory.CreateClient().PostAsJsonAsync("/api/plan", new { type = "hire", stream = "Sales" });
        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);
        Assert.Contains("No such stream", await response.Content.ReadAsStringAsync());
    }
}
