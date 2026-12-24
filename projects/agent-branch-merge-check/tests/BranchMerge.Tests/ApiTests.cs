using System.Net;
using System.Net.Http.Json;
using System.Text;
using BranchMerge;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;

namespace BranchMerge.Tests;

public class ApiTests(WebApplicationFactory<Program> app) : IClassFixture<WebApplicationFactory<Program>>
{
    readonly HttpClient http = app.WithWebHostBuilder(b => b.UseSetting("environment", "Production")).CreateClient();

    [Theory]
    [InlineData("/health")]
    [InlineData("/")]
    [InlineData("/swagger/v1/swagger.json")]
    public async Task Pages_answer(string path) => Assert.Equal(HttpStatusCode.OK, (await http.GetAsync(path)).StatusCode);

    [Fact]
    public async Task The_sample_goes_round_trip()
    {
        CheckRequest q = (await http.GetFromJsonAsync<CheckRequest>("/api/sample"))!;
        Report r = (await (await http.PostAsJsonAsync("/api/check", q)).Content.ReadFromJsonAsync<Report>())!;
        Assert.Equal("hold", r.Verdict);
    }

    [Theory]
    [InlineData("", 400)]
    [InlineData("{", 400)]
    [InlineData("[]", 400)]
    [InlineData("{\"base\":null,\"branches\":[null,null]}", 422)]
    [InlineData("{\"base\":\"x\",\"branches\":[{\"name\":\"a\"},{\"name\":\"b\"}]}", 422)]
    [InlineData("{\"base\":\"class A{}\",\"branches\":[{\"name\":\"a\",\"code\":\"class A{}\"},{\"name\":\"b\",\"code\":\"class A{}\"}]}", 422)]
    public async Task Wrong_input_gets_a_readable_answer(string body, int status)
    {
        foreach (string path in new[] { "/api/check", "/api/repair", "/api/instructions" })
        {
            HttpResponseMessage r = await http.PostAsync(path, new StringContent(body, Encoding.UTF8, "application/json"));
            Assert.Equal(status, (int)r.StatusCode);
            Assert.Contains("message", await r.Content.ReadAsStringAsync());
        }
    }

    [Fact]
    public async Task Two_visitors_at_once_get_their_own_answers()
    {
        const string own = "public static class P { public static bool F(int age) { return age > 17; } }\n";
        var mine = new CheckRequest(own, [new("a", "", own.Replace("17", "18"), ""), new("b", "", own, "")]);
        HttpResponseMessage[] both = await Task.WhenAll(http.PostAsJsonAsync("/api/check", Sample.Request), http.PostAsJsonAsync("/api/check", mine));
        Assert.Equal(486, (await both[0].Content.ReadFromJsonAsync<Report>())!.Cases);
        Assert.Equal("P.F", (await both[1].Content.ReadFromJsonAsync<Report>())!.Entry);
    }
}
