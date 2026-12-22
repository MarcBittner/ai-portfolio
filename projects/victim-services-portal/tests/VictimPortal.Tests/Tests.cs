using System.Text.RegularExpressions;
using Microsoft.AspNetCore.Mvc.Testing;
using VictimPortal.Web.Data;
using Xunit;

namespace VictimPortal.Tests;

public class DataTests
{
    private static Portal NewPortal() => new(new OrgService(
    [
        new ClaimValidationPlugin(TimeProvider.System), new ClaimNumberPlugin(), new ClaimTaskPlugin(),
        new ClaimWorkflowPlugin(), new ClaimStatusNoticePlugin(), new CustodyNoticePlugin(),
    ]), TimeProvider.System);

    private static Person Named(Portal p, string name) => p.People().Single(x => x.Name == name);

    private static Entity Claim(Portal p, Person who, Guid caseId, decimal amount = 450m) => new("claim")
    {
        ["contactid"] = who.Id, ["incidentid"] = caseId, ["expensetype"] = "counselling",
        ["amount"] = amount, ["expensedate"] = p.Today,
    };

    [Fact]
    public void Plugins_number_the_claim_and_tell_the_person()
    {
        var p = NewPortal();
        var maria = Named(p, "Maria Reyes");
        p.Org.Create(Claim(p, maria, p.CaseFor(maria.Id).Id));
        var claim = Assert.Single(p.Mine("claim", maria.Id));
        Assert.Equal("VC-1042", claim.Text("name"));
        Assert.Equal("Received", claim.Text("status"));
        Assert.Contains(p.Mine("notification", maria.Id), n => n.Text("subject") == "VC-1042");
    }

    [Theory]
    [InlineData(0)]
    [InlineData(-5)]
    [InlineData(25001)]
    public void Bad_amounts_are_rejected_and_nothing_is_saved(int amount)
    {
        var p = NewPortal();
        var maria = Named(p, "Maria Reyes");
        var e = Assert.Throws<InvalidPluginExecutionException>(() => p.Org.Create(Claim(p, maria, p.CaseFor(maria.Id).Id, amount)));
        Assert.Equal("amount", e.Message);
        Assert.Empty(p.Mine("claim", maria.Id));
    }

    [Fact]
    public void Nobody_can_claim_against_another_persons_case()
    {
        var p = NewPortal();
        var maria = Named(p, "Maria Reyes");
        var james = Named(p, "James Okafor");
        var e = Assert.Throws<InvalidPluginExecutionException>(() => p.Org.Create(Claim(p, maria, p.CaseFor(james.Id).Id)));
        Assert.Equal("not-your-case", e.Message);
    }

    [Fact]
    public void Workflow_does_not_skip_review()
    {
        var p = NewPortal();
        var claim = p.Org.RetrieveMultiple(Fetch.All("claim", "name")).Single();
        Assert.Throws<InvalidPluginExecutionException>(() => p.Org.Update(new Entity("claim", claim.Id) { ["status"] = "Approved" }));
        p.Org.Update(new Entity("claim", claim.Id) { ["status"] = "In review" });
        p.Org.Update(new Entity("claim", claim.Id) { ["status"] = "Approved" });
        Assert.Equal("Approved", p.Org.Retrieve("claim", claim.Id).Text("status"));
    }

    [Fact]
    public void Custody_feed_notifies_every_victim_of_that_person_once()
    {
        var p = NewPortal();
        Assert.Contains("Victims notified: 2", CustodyFeed.Apply(p.Org, CustodyFeed.Sample));
        Assert.Contains("already", CustodyFeed.Apply(p.Org, CustodyFeed.Sample));
        foreach (var name in new[] { "Maria Reyes", "Lucía Fernández" })
            Assert.Single(p.Mine("notification", Named(p, name).Id), n => n.Text("template") == "custody-Released");
        Assert.DoesNotContain(p.Mine("notification", Named(p, "James Okafor").Id), n => n.Text("template").StartsWith("custody"));
    }

    [Theory]
    [InlineData("<!DOCTYPE x [<!ENTITY a SYSTEM \"file:///etc/passwd\">]><CustodyUpdate>&a;</CustodyUpdate>")]
    [InlineData("<CustodyUpdate><BookingNumber>BK-0</BookingNumber><Status>Released</Status></CustodyUpdate>")]
    [InlineData("<CustodyUpdate><BookingNumber>BK-5521</BookingNumber><Status>Gone</Status></CustodyUpdate>")]
    [InlineData("not xml")]
    public void Bad_feed_messages_are_rejected(string xml) =>
        Assert.Throws<FormatException>(() => CustodyFeed.Apply(NewPortal().Org, xml));

    [Fact]
    public void FetchXml_filters_orders_and_limits()
    {
        var p = NewPortal();
        var rows = p.Org.RetrieveMultiple(
            "<fetch top=\"2\"><entity name=\"incident\"><filter type=\"or\"><condition attribute=\"status\" operator=\"eq\" value=\"Open\"/>" +
            "<condition attribute=\"offense\" operator=\"like\" value=\"%stalk%\"/></filter><order attribute=\"name\" descending=\"true\"/></entity></fetch>");
        Assert.Equal(["VS-0163", "VS-0157"], rows.Select(r => r.Text("name")));
    }
}

public class PageTests(WebApplicationFactory<Program> factory) : IClassFixture<WebApplicationFactory<Program>>
{
    [Fact]
    public async Task Spanish_page_declares_its_language_and_labels_every_field()
    {
        var html = await factory.CreateClient().GetStringAsync("/?lang=es");
        Assert.Contains("<html lang=\"es\">", html);
        Assert.Contains("Estado de custodia del acusado", System.Net.WebUtility.HtmlDecode(html));
        foreach (Match m in Regex.Matches(html, "<(select|textarea|input)\\b[^>]*>"))
        {
            if (m.Value.Contains("type=\"hidden\"")) continue;
            var id = Regex.Match(m.Value, "\\bid=\"([^\"]+)\"").Groups[1].Value;
            Assert.Contains($"for=\"{id}\"", html);
        }
    }

    [Fact]
    public async Task Health_answers_and_posts_need_a_token()
    {
        var client = factory.CreateClient();
        Assert.Contains("ok", await client.GetStringAsync("/health"));
        var post = await client.PostAsync("/Portal/Reset", new FormUrlEncodedContent([]));
        Assert.Equal(System.Net.HttpStatusCode.BadRequest, post.StatusCode);
    }
}
