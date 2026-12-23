using System.Net;
using System.Net.Http.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using ReleaseGate;
using Xunit;

public class GateTests
{
    private static Release Sample(string id) => Samples.All.Single(r => r.Id == id);

    [Theory]
    [InlineData("field-service", 7, 1)]
    [InlineData("quote-to-order", 3, 2)]
    [InlineData("customer-service", 1, 2)]
    public void Samples_report_their_faults_for_prod(string id, int blockers, int warnings)
    {
        var review = Gate.Run(Sample(id), "Prod");
        Assert.Equal((blockers, warnings), (review.Blockers, review.Warnings));
    }

    [Theory]
    [InlineData("field-service")]
    [InlineData("quote-to-order")]
    [InlineData("customer-service")]
    public void Applying_every_fix_clears_the_release(string id)
    {
        var release = Sample(id);
        for (var i = 0; i < 20 && Gate.Run(release, "Prod").Findings.Length > 0; i++)
            release = Gate.Fix(release, Gate.Run(release, "Prod").Findings[0].Id, "Prod");
        Assert.Equal("Ready for Prod", Gate.Run(release, "Prod").Verdict);
    }

    [Fact]
    public void Missing_value_only_blocks_the_environment_that_lacks_it()
    {
        Assert.Contains(Gate.Run(Sample("field-service"), "Prod").Findings, f => f.Id == "envvar:mfg_ErpBaseUrl");
        Assert.DoesNotContain(Gate.Run(Sample("field-service"), "Test").Findings, f => f.Id == "envvar:mfg_ErpBaseUrl");
    }

    [Theory]
    [InlineData("Field technician", "Write", 1)]
    [InlineData("Field technician", "Read", 1)]
    [InlineData("Service manager, Americas", "Read", 2)]
    [InlineData("Support lead", "Read", 3)]
    [InlineData("Seller, Europe", "Read", 0)]
    public void Privilege_depth_decides_which_work_orders_a_user_reaches(string user, string action, int allowed) =>
        Assert.Equal(allowed, Access.Check(Sample("field-service"), user, "workorder", action).Count(d => d.Allowed));

    [Fact]
    public async Task Api_reviews_and_rejects_bad_input()
    {
        await using var factory = new WebApplicationFactory<Program>();
        var client = factory.CreateClient();
        var ok = await client.PostAsJsonAsync("/api/review", new { release = Sample("quote-to-order"), target = "Prod" });
        Assert.Contains("Blocked for Prod", await ok.Content.ReadAsStringAsync());
        var bad = await client.PostAsJsonAsync("/api/review", new { release = new { title = "x" }, target = "Prod" });
        Assert.Equal(HttpStatusCode.BadRequest, bad.StatusCode);
        Assert.Equal(HttpStatusCode.OK, (await client.GetAsync("/health")).StatusCode);
    }
}
