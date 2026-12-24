using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using StatementDesk;

namespace StatementDesk.Tests;

public class SampleDayTests
{
    [Fact]
    public void The_day_has_seven_held_statements_and_seven_causes()
    {
        var w = Sample.Create();
        Assert.Equal(["BOS", "SIN", "ZRH"], Rules.ReadyStores(w).Order());
        Assert.Equal(["cash-rounding", "charge-line-missing", "item-not-released", "offline-copy", "payment-missing", "serial-mismatch", "upload-gap"],
            Diagnosis.Causes(w).Select(c => c.Kind).Order());
    }

    [Fact]
    public void Every_cause_has_exactly_one_accepted_fix_and_the_order_does_not_matter()
    {
        foreach (var reverse in new[] { false, true })
        {
            var w = Sample.Create();
            while (Diagnosis.Causes(w) is { Count: > 0 } causes)
            {
                var cause = reverse ? causes[^1] : causes[0];
                var fix = Assert.Single(cause.Fixes, f => Diagnosis.Judge(w, causes, cause, f).Accepted);
                fix.Apply(w);
                Assert.DoesNotContain(Diagnosis.Causes(w), c => c.Id == cause.Id);
            }
            Assert.Equal(10, Rules.ReadyStores(w).Count);
        }
    }

    [Fact]
    public void Postings_balance_and_clear_the_receivable()
    {
        var w = Sample.Create();
        foreach (var store in Rules.ReadyStores(w))
        {
            var all = Desk.Steps.Select(s => Desk.Entries(w, store, s.Id)).ToList();
            Assert.All(all, e => Assert.Equal(e.Sum(x => x.Debit), e.Sum(x => x.Credit)));
            Assert.Equal(0, all.SelectMany(e => e).Where(e => e.Account.StartsWith("1100")).Sum(e => e.Debit - e.Credit));
        }
        // The Boston drawer was counted 3.00 short.
        Assert.Contains(Desk.Entries(w, "BOS", "drawer"), e => e is { Account: "6910 Cash over and short", Debit: 3m });
    }
}

public sealed class ApiTests : IDisposable
{
    readonly string folder = Path.Combine(Path.GetTempPath(), "desk-" + Guid.NewGuid().ToString("N"));
    readonly WebApplicationFactory<Program> app;
    readonly HttpClient http;

    public ApiTests()
    {
        app = new WebApplicationFactory<Program>().WithWebHostBuilder(b => b.UseEnvironment("Production").UseSetting("DataFolder", folder));
        http = app.CreateClient();
    }

    public void Dispose()
    {
        app.Dispose();
        Microsoft.Data.Sqlite.SqliteConnection.ClearAllPools();
        Directory.Delete(folder, true);
    }

    Task<JsonElement> Get(string url) => http.GetFromJsonAsync<JsonElement>(url);
    Task<HttpResponseMessage> Post(string store, string fault) => http.PostAsJsonAsync($"/api/statements/{store}/post", new { fault });
    static string[] Vouchers(JsonElement s, string step) =>
        [.. s.GetProperty("vouchers").EnumerateArray().Where(v => v.GetProperty("step").GetString() == step).Select(v => v.GetProperty("number").GetString()!)];

    [Fact]
    public async Task A_lost_reply_is_resumed_without_a_second_invoice()
    {
        Assert.Equal(HttpStatusCode.FailedDependency, (await Post("ZRH", "reply-lost")).StatusCode);
        var stopped = await Get("/api/statements/ZRH");
        Assert.Equal("stopped", stopped.GetProperty("state").GetString());
        Assert.Equal(["done", "unknown", "waiting", "waiting", "waiting"], stopped.GetProperty("steps").EnumerateArray().Select(s => s.GetProperty("state").GetString()));
        var first = Assert.Single(Vouchers(stopped, "invoice"));

        Assert.Equal(HttpStatusCode.OK, (await Post("ZRH", "none")).StatusCode);
        var posted = await Get("/api/statements/ZRH");
        Assert.Equal("posted", posted.GetProperty("state").GetString());
        Assert.Equal(first, Assert.Single(Vouchers(posted, "invoice")));
        Assert.Contains("already had", posted.GetProperty("steps")[1].GetProperty("note").GetString());
        Assert.Equal(0, posted.GetProperty("receivableLeft").GetDecimal());
    }

    [Fact]
    public async Task Reset_works_after_posting_and_empties_the_ledger()
    {
        await Post("ZRH", "none");
        await Post("BOS", "reply-lost");
        Assert.Equal(HttpStatusCode.OK, (await http.PostAsync("/api/reset", null)).StatusCode);
        var s = await Get("/api/statements/ZRH");
        Assert.Equal("ready", s.GetProperty("state").GetString());
        Assert.Equal(0, s.GetProperty("vouchers").GetArrayLength());
        Assert.Equal(HttpStatusCode.OK, (await Post("ZRH", "none")).StatusCode);
    }

    [Fact]
    public async Task Head_office_down_writes_nothing_and_can_be_resumed()
    {
        Assert.Equal(HttpStatusCode.FailedDependency, (await Post("BOS", "down")).StatusCode);
        Assert.Equal(0, (await Get("/api/statements/BOS")).GetProperty("vouchers").GetArrayLength());
        Assert.Equal(HttpStatusCode.OK, (await Post("BOS", "none")).StatusCode);
    }

    [Fact]
    public async Task Twenty_visitors_posting_at_once_post_once()
    {
        var answers = await Task.WhenAll(Enumerable.Range(0, 20).Select(_ => Post("SIN", "none")));
        Assert.Single(answers, a => a.StatusCode == HttpStatusCode.OK);
        Assert.Equal(19, answers.Count(a => a.StatusCode == HttpStatusCode.Conflict));
        Assert.Single(Vouchers(await Get("/api/statements/SIN"), "invoice"));
    }

    [Fact]
    public async Task A_held_statement_cannot_post_and_a_refused_fix_changes_nothing()
    {
        Assert.Equal(HttpStatusCode.Conflict, (await Post("PAR", "none")).StatusCode);
        var cause = await Get("/api/causes/payment-missing-mia");
        var bad = await http.PostAsJsonAsync("/api/causes/payment-missing-mia/fix", new { fix = "match-total", fingerprint = cause.GetProperty("fingerprint").GetString() });
        Assert.Equal(HttpStatusCode.UnprocessableEntity, bad.StatusCode);
        Assert.Equal(cause.ToString(), (await Get("/api/causes/payment-missing-mia")).ToString());
    }

    [Fact]
    public async Task The_second_visitor_on_the_same_cause_is_told_and_a_stale_view_is_refused()
    {
        var url = "/api/causes/payment-missing-mia/fix";
        Assert.Equal(HttpStatusCode.Conflict, (await http.PostAsJsonAsync(url, new { fix = "restore-payment", fingerprint = "old" })).StatusCode);
        var print = (await Get("/api/causes/payment-missing-mia")).GetProperty("fingerprint").GetString();
        var both = await Task.WhenAll(Enumerable.Range(0, 2).Select(_ => http.PostAsJsonAsync(url, new { fix = "restore-payment", fingerprint = print })));
        Assert.Equal([HttpStatusCode.OK, HttpStatusCode.Conflict], both.Select(b => b.StatusCode).Order());
        Assert.Equal(HttpStatusCode.OK, (await Post("MIA", "none")).StatusCode);
    }

    [Fact]
    public async Task The_ledger_refuses_the_same_key_with_other_amounts()
    {
        var ledger = new HeadOffice(Path.Combine(folder, "other.db"));
        ledger.Reset();
        Entry[] ten = [new("a", 10, 0), new("b", 0, 10)], eleven = [new("a", 11, 0), new("b", 0, 11)];
        Assert.False(ledger.Post("k", "s", "stock", "USD", ten, "none").AlreadyThere);
        Assert.True(ledger.Post("k", "s", "stock", "USD", ten, "none").AlreadyThere);
        Assert.Throws<LedgerRefused>(() => ledger.Post("k", "s", "stock", "USD", eleven, "none"));
        Assert.Throws<LedgerRefused>(() => ledger.Post("k2", "s", "stock", "USD", [new("a", 10, 0)], "none"));
        await Task.CompletedTask;
    }

    [Fact]
    public async Task Freed_value_leaves_out_copies_and_counts_sales_still_on_the_register()
    {
        // Osaka uploaded 5,153,500 JPY, 470,000 of it twice: 4,683,500 * 0.0066 = 30,911.
        // Chicago uploaded 32,041.46 USD and 1,912.84 is still on the register: 33,954.
        var causes = (await Get("/api/day")).GetProperty("causes").EnumerateArray().ToList();
        decimal Freed(string id) => causes.Single(c => c.GetProperty("id").GetString() == id).GetProperty("freesUsd").GetDecimal();
        Assert.Equal(30911m, Freed("offline-copy-osa-2"));
        Assert.Equal(33954m, Freed("upload-gap-chi-2"));
        var order = causes.Select(c => c.GetProperty("freesUsd").GetDecimal()).ToList();
        Assert.Equal(order.OrderDescending(), order);
    }

    [Fact]
    public async Task Reading_and_posting_during_resets_never_fails()
    {
        var answers = await Task.WhenAll(Enumerable.Range(0, 240).Select(i => Task.Run(() => (i % 4) switch
        {
            0 => http.PostAsync("/api/reset", null),
            1 => Post("ZRH", "none"),
            _ => http.GetAsync("/api/statements/ZRH"),
        })));
        Assert.DoesNotContain(answers, a => (int)a.StatusCode >= 500);
    }

    [Fact]
    public async Task The_day_is_never_kept_by_a_cache_and_the_example_shows_only_fields_that_count()
    {
        var r = await http.GetAsync("/api/check/example");
        Assert.True(r.Headers.CacheControl?.NoStore);
        var sale = (await r.Content.ReadFromJsonAsync<JsonElement>()).GetProperty("transactions")[0];
        Assert.False(sale.TryGetProperty("paid", out _));
        Assert.False(sale.TryGetProperty("shiftId", out _));
    }

    [Fact]
    public async Task Evidence_that_was_not_supplied_is_open_not_ruled_out()
    {
        var node = System.Text.Json.Nodes.JsonNode.Parse(await http.GetStringAsync("/api/check/example"))!;
        node.AsObject().Remove("settlements");
        var r = await http.PostAsync("/api/check", new StringContent(node.ToJsonString(), System.Text.Encoding.UTF8, "application/json"));
        var evidence = (await r.Content.ReadFromJsonAsync<JsonElement>()).GetProperty("causes")[0].GetProperty("evidence");
        var card = evidence.EnumerateArray().Single(e => e.GetProperty("text").GetString()!.Contains("no settlement file"));
        Assert.False(card.TryGetProperty("fits", out _));
    }

    [Fact]
    public async Task Own_export_is_diagnosed_and_an_edit_changes_the_answer()
    {
        var text = await http.GetStringAsync("/api/check/example");
        async Task<JsonElement> Run(string body)
        {
            var r = await http.PostAsync("/api/check", new StringContent(body, System.Text.Encoding.UTF8, "application/json"));
            Assert.Equal(HttpStatusCode.OK, r.StatusCode);
            return await r.Content.ReadFromJsonAsync<JsonElement>();
        }
        var found = await Run(text);
        Assert.False(found.GetProperty("ready").GetBoolean());
        Assert.Equal("payment-missing", found.GetProperty("causes")[0].GetProperty("kind").GetString());

        var node = System.Text.Json.Nodes.JsonNode.Parse(text)!;
        node["settlements"]!.AsArray().RemoveAt(1);
        Assert.Equal("unknown", (await Run(node.ToJsonString())).GetProperty("causes")[0].GetProperty("kind").GetString());
    }

    [Fact]
    public async Task Oversized_exports_are_refused_in_words()
    {
        var big = await http.PostAsync("/api/check", new StringContent(new string(' ', 1_000_001), System.Text.Encoding.UTF8, "application/json"));
        Assert.Equal(HttpStatusCode.RequestEntityTooLarge, big.StatusCode);
        Assert.Contains("too large", await big.Content.ReadAsStringAsync());

        var ex = Check.Example();
        var sale = ex.Transactions![0];
        var many = ex with
        {
            Stock = [],
            Transactions = [.. Enumerable.Range(0, 101).Select(i => sale with { Id = $"{i}", Receipt = $"R{i}", Lines = [sale.Lines[0] with { Serial = $"Z{i}" }] })],
        };
        var wrong = await http.PostAsJsonAsync("/api/check", many);
        Assert.Equal(HttpStatusCode.UnprocessableEntity, wrong.StatusCode);
        Assert.Contains("101 serials", await wrong.Content.ReadAsStringAsync());
    }

    [Theory]
    [InlineData("{")]
    [InlineData("null")]
    [InlineData("[]")]
    [InlineData("{}")]
    [InlineData("{\"store\":{\"id\":\"X\"},\"transactions\":[null]}")]
    [InlineData("{\"store\":{\"id\":\"X\",\"entity\":\"US\",\"currency\":\"USD\",\"decimals\":2,\"cashStep\":0.01},\"transactions\":[null]}")]
    [InlineData("{\"store\":{\"id\":\"X\",\"entity\":\"US\",\"currency\":\"USD\",\"decimals\":2,\"cashStep\":0},\"transactions\":[{\"id\":\"1\"}]}")]
    [InlineData("{\"store\":{\"id\":\"X\",\"entity\":\"US\",\"currency\":\"USD\",\"decimals\":2,\"cashStep\":0.01},\"transactions\":[{\"id\":\"1\",\"receipt\":\"r\",\"store\":\"X\",\"total\":1e30}]}")]
    [InlineData("{\"store\":{\"id\":\"X\",\"entity\":\"US\",\"currency\":\"USD\",\"decimals\":2,\"cashStep\":1e-28},\"transactions\":[{\"id\":\"1\",\"receipt\":\"r\",\"store\":\"X\",\"total\":900000000,\"lines\":[{\"item\":\"MISC\",\"qty\":1}],\"payments\":[{\"tender\":\"cash\",\"amount\":5}]}]}")]
    public async Task Broken_exports_are_refused_with_a_reason(string body)
    {
        var r = await http.PostAsync("/api/check", new StringContent(body, System.Text.Encoding.UTF8, "application/json"));
        Assert.Equal(HttpStatusCode.UnprocessableEntity, r.StatusCode);
        Assert.False(string.IsNullOrEmpty((await r.Content.ReadFromJsonAsync<JsonElement>()).GetProperty("error").GetString()));
    }
}
