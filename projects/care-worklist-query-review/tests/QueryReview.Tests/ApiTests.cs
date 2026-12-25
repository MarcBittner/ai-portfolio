using System.Net;
using System.Net.Http.Json;
using System.Reflection;
using System.Text;
using System.Text.Json;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Http;
using QueryReview.Clinic;

namespace QueryReview.Tests;

public class ApiTests(WebApplicationFactory<Program> factory) : IClassFixture<WebApplicationFactory<Program>>
{
    readonly HttpClient _http = factory.CreateClient();
    static readonly CareTask Results = CareTasks.Find("results");

    async Task<(HttpStatusCode, JsonElement)> Post(string path, object body, HttpClient? http = null)
    {
        var r = await (http ?? _http).PostAsJsonAsync(path, body);
        return (r.StatusCode, await r.Content.ReadFromJsonAsync<JsonElement>());
    }

    static List<Kept> SomeKept(Reviewer reviewer)
    {
        var v = reviewer.Review(new("results", null, Results.Attempts[0].Code, null, null), default).Result;
        return [.. v.Groups.Select(g => new Kept(g.Example, g.Fact, true))];
    }

    [Fact]
    public async Task Page_health_and_a_review_answer()
    {
        Assert.Contains("In use today", await _http.GetStringAsync("/"));
        Assert.Contains("ok", await _http.GetStringAsync("/health"));
        var (status, body) = await Post("/api/review", new { task = "results", code = Results.Attempts[2].Code });
        Assert.Equal((HttpStatusCode.OK, "Can merge"), (status, body.GetProperty("word").GetString()));
    }

    [Fact]
    public async Task Wrong_requests_get_words()
    {
        foreach (var body in new object[] { new { task = "nope", code = "x" }, new { task = "results", code = "x", today = "y" }, new { task = "results", kept = new[] { new { key = 999999, fact = "x", listed = true } } }, new { task = 5 } })
        {
            var (status, answer) = await Post("/api/review", body);
            Assert.Equal(HttpStatusCode.UnprocessableEntity, status);
            Assert.NotEmpty(answer.GetProperty("error").GetString()!);
        }
        var (empty, said) = await Post("/api/review", new { task = "results" });
        Assert.Equal((HttpStatusCode.OK, "There is no code to run."), (empty, said.GetProperty("headline").GetString()));
        var bad = await _http.PostAsync("/api/review", new StringContent("{", Encoding.UTF8, "application/json"));
        Assert.Equal(HttpStatusCode.UnprocessableEntity, bad.StatusCode);
    }

    [Fact]
    public async Task Without_a_model_the_prepared_attempt_comes_and_is_called_that()
    {
        var (_, next) = await Post("/api/next", new { task = "results", code = Results.Attempts[0].Code });
        Assert.Equal(("prepared", Results.Attempts[1].Code), (next.GetProperty("source").GetString(), next.GetProperty("code").GetString()));
        (_, next) = await Post("/api/next", new { task = "results", code = "return new List<ReviewRow>();" });
        Assert.Equal("none", next.GetProperty("source").GetString());
    }

    sealed class Fake(Func<HttpRequestMessage, string> answer) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage r, CancellationToken t) => Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
        { Content = JsonContent.Create(new { choices = new[] { new { message = new { content = answer(r) } } } }) });
    }

    HttpClient With(Func<HttpRequestMessage, string> answer) => factory.WithWebHostBuilder(b => b.UseSetting("LLM_GATEWAY_URL", "http://model.test").ConfigureServices(s =>
        s.AddHttpClient<Agent>().ConfigurePrimaryHttpMessageHandler(() => new Fake(answer)))).CreateClient();

    [Fact]
    public async Task A_models_code_is_checked_before_it_is_taken_over_and_no_patient_is_sent()
    {
        var sent = "";
        var good = With(r => { sent = r.Content!.ReadAsStringAsync().Result; return "Here:\n```csharp\n" + Results.Attempts[2].Code + "\n```"; });
        var (_, next) = await Post("/api/next", new { task = "results", code = Results.Attempts[0].Code }, good);
        Assert.Equal(("model", Results.Attempts[2].Code), (next.GetProperty("source").GetString(), next.GetProperty("code").GetString()));
        Assert.DoesNotContain(Seed.Patients().Select(p => p.Name).Distinct(), sent.Contains);

        var bad = With(_ => "```csharp\nSystem.IO.File.Delete(\"x\"); return new List<ReviewRow>();\n```");
        (_, next) = await Post("/api/next", new { task = "results", code = Results.Attempts[0].Code }, bad);
        Assert.Equal("prepared", next.GetProperty("source").GetString());
        Assert.Contains("not taken over", next.GetProperty("why").GetString());
    }

    [Fact]
    public async Task A_dead_model_falls_back()
    {
        var dead = factory.WithWebHostBuilder(b => b.UseSetting("LLM_GATEWAY_URL", "http://127.0.0.1:9")).CreateClient();
        var (status, next) = await Post("/api/next", new { task = "results", code = Results.Attempts[0].Code }, dead);
        Assert.Equal((HttpStatusCode.OK, "prepared"), (status, next.GetProperty("source").GetString()));
        Assert.Contains("usable", next.GetProperty("why").GetString());
    }

    [Fact]
    public async Task The_written_xunit_file_compiles_and_catches_the_first_attempt_only()
    {
        var reviewer = factory.Services.GetRequiredService<Reviewer>();
        var kept = SomeKept(reviewer);
        var (_, body) = await Post("/api/tests", new { task = "results", kept });
        var file = body.GetProperty("text").GetString()!;
        Assert.Equal((3, 0), await Outcome(file, Results.Attempts[0].Code));
        Assert.Equal((0, 3), await Outcome(file, Results.Attempts[2].Code));
    }

    [Theory]
    [InlineData("refills")]
    [InlineData("visits")]
    public async Task The_other_lists_can_be_written_as_tests_too(string id)
    {
        var task = CareTasks.Find(id);
        var reviewer = factory.Services.GetRequiredService<Reviewer>();
        var all = Seed.Patients().SelectMany(task.Subjects).First(s => s.Facts.Any(f => f.Value is "once" or "Paused"));
        var fact = all.Facts.First(f => f.Value is "once" or "Paused");
        var file = TestWriter.Write(task, [new(all.Key, fact.Id, false)], reviewer);
        Assert.Equal((0, 1), await Outcome(file, "return new List<" + task.Row + ">();", task.Row));
    }

    static async Task<(int Red, int Green)> Outcome(string file, string method, string row = "ReviewRow")
    {
        const string usings = "global using System; global using System.Linq; global using System.Collections.Generic; global using System.Threading.Tasks; using Microsoft.EntityFrameworkCore; using QueryReview.Clinic;\n";
        var queries = $"{usings}public static class Queries {{ public static async Task<List<{row}>> Run(ClinicDb db, DateOnly today) {{\n{method}\n}} }}";
        var refs = ((string)AppContext.GetData("TRUSTED_PLATFORM_ASSEMBLIES")!).Split(Path.PathSeparator)
            .Concat(Directory.GetFiles(AppContext.BaseDirectory, "*.dll").Where(f => Path.GetFileName(f) is var n && (n.StartsWith("xunit.") || n.StartsWith("Microsoft.EntityFramework") || n.StartsWith("Microsoft.Data.Sqlite") || n.StartsWith("QueryReview.dll"))))
            .DistinctBy(Path.GetFileName).Select(p => MetadataReference.CreateFromFile(p));
        var made = CSharpCompilation.Create("t" + Guid.NewGuid().ToString("N"), [CSharpSyntaxTree.ParseText(file), CSharpSyntaxTree.ParseText(queries)], refs, new(OutputKind.DynamicallyLinkedLibrary));
        using var bytes = new MemoryStream();
        var result = made.Emit(bytes);
        Assert.True(result.Success, string.Join("\n", result.Diagnostics.Where(d => d.Severity == DiagnosticSeverity.Error)) + "\n" + file);
        int red = 0, green = 0;
        foreach (var type in Assembly.Load(bytes.ToArray()).GetExportedTypes())
            foreach (var fact in type.GetMethods().Where(m => m.GetCustomAttributes().Any(a => a.GetType().Name == "FactAttribute")))
                try { await (Task)fact.Invoke(Activator.CreateInstance(type), null)!; green++; }
                catch (Xunit.Sdk.XunitException) { red++; }
        return (red, green);
    }
}
