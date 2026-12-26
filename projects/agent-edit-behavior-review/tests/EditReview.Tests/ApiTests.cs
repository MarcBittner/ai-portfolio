using System.Net;
using System.Net.Http.Json;
using System.Text;
using System.Text.Json;
using EditReview;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;

public class ApiTests(ApiTests.App app) : IClassFixture<ApiTests.App>
{
    public sealed class App : WebApplicationFactory<Program>
    {
        protected override void ConfigureWebHost(IWebHostBuilder builder) => builder.UseEnvironment("Testing");
    }

    readonly HttpClient http = app.CreateClient();

    [Fact]
    public async Task Health_and_page_answer()
    {
        Assert.Equal(HttpStatusCode.OK, (await http.GetAsync("/health")).StatusCode);
        Assert.Contains("the ticket", await http.GetStringAsync("/"));
    }

    [Theory]
    [InlineData("{}", 422)]
    [InlineData("not json", 400)]
    [InlineData("{\"before\":\"class A {\",\"after\":\"class A {}\"}", 422)]
    [InlineData("null", 400)]
    public async Task Bad_requests_get_a_sentence_and_no_stack_trace(string body, int status)
    {
        var r = await http.PostAsync("/api/review", new StringContent(body, Encoding.UTF8, "application/json"));
        Assert.Equal(status, (int)r.StatusCode);
        var text = await r.Content.ReadAsStringAsync();
        Assert.Contains("error", text);
        Assert.DoesNotContain("   at ", text);
    }

    [Fact]
    public async Task Two_visitors_at_once_get_their_own_answers()
    {
        var both = await Task.WhenAll(new[] { "pause", "panel" }.Select(async id =>
        {
            var r = await http.PostAsJsonAsync("/api/review", Samples.All.Single(s => s.Id == id).Change);
            return JsonDocument.Parse(await r.Content.ReadAsStringAsync()).RootElement.GetProperty("edits").EnumerateArray().Sum(e => e.GetProperty("behaviours").GetArrayLength());
        }));
        Assert.Equal([3, 0], both);
    }
}
