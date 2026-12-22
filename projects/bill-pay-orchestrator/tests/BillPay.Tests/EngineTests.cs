using System.Net;
using System.Net.Http.Json;
using BillPay;
using Microsoft.AspNetCore.Mvc.Testing;
using Xunit;

namespace BillPay.Tests;

public class EngineTests
{
    private readonly Engine _engine = new();
    private Bill Bill(string id) => _engine.Bills.First(b => b.Id == id);
    private PayResult Pay(string id, string product = "bill-pay", bool approved = false) =>
        _engine.Pay(Bill(id), product, "bank", approved);

    [Fact]
    public void Repeat_request_sends_money_once()
    {
        var first = Pay("B-101");
        var second = Pay("B-101");
        Assert.True(second.Duplicate);
        Assert.Same(first.Payment, second.Payment);
        Assert.Equal(1, _engine.Providers.Sum(p => p.MoneyMovements));
        Assert.Single(_engine.Ledger.Entries);
    }

    [Fact]
    public void Cheapest_provider_first_then_failover_when_it_refuses()
    {
        Assert.Equal("Kestrel", Pay("B-101").Payment.Provider);
        _engine.SetHealth("Kestrel", Health.Down);
        var payment = Pay("B-102").Payment;
        Assert.Equal("Harrier", payment.Provider);
        Assert.Equal(Status.Paid, payment.Status);
    }

    [Fact]
    public void Lost_reply_does_not_fail_over_and_status_check_posts_once()
    {
        _engine.SetHealth("Kestrel", Health.LosesReplies);
        var payment = Pay("B-102").Payment;
        Assert.Equal(Status.Unconfirmed, payment.Status);
        Assert.Empty(_engine.Ledger.Entries);
        Assert.True(Pay("B-102").Duplicate);

        _engine.CheckStatus(payment.Id);
        _engine.CheckStatus(payment.Id);
        Assert.Equal(Status.Paid, payment.Status);
        Assert.Single(_engine.Ledger.Entries);
        Assert.Equal(1, _engine.Providers.Sum(p => p.MoneyMovements));
    }

    [Fact]
    public void Risk_limits_belong_to_the_product()
    {
        Assert.Equal(Status.Held, Pay("B-103").Payment.Status);
        Assert.Equal(Status.Blocked, new Engine().Pay(Bill("B-103"), "payroll", "bank").Payment.Status);
        Assert.Equal(Status.Paid, Pay("B-103", approved: true).Payment.Status);
    }

    [Fact]
    public void Approval_needs_a_held_payment()
    {
        Assert.Equal(Status.Held, Pay("B-103", approved: true).Payment.Status);
    }

    [Fact]
    public void Copy_of_a_paid_bill_is_held()
    {
        Pay("B-101");
        var copy = Pay("B-105").Payment;
        Assert.Equal(Status.Held, copy.Status);
        Assert.Contains(copy.Signals, s => s.Rule == "possible-duplicate");
    }

    [Fact]
    public void New_product_reuses_the_pipeline_and_its_markets_are_enforced()
    {
        var product = _engine.AddProduct("Contractor payouts", ["NZ"], 30, 70)!;
        Assert.Equal(Status.Paid, Pay("B-101", product.Id).Payment.Status);
        Assert.Equal(Status.Rejected, Pay("B-102", product.Id).Payment.Status);
        Assert.Equal(Status.Paid, Pay("B-102").Payment.Status);
    }

    [Fact]
    public void No_provider_fails_cleanly_and_can_be_retried()
    {
        foreach (var p in _engine.Providers) _engine.SetHealth(p.Name, Health.Down);
        Assert.Equal(Status.Failed, Pay("B-101").Payment.Status);
        _engine.SetHealth("Kestrel", Health.Up);
        Assert.Equal(Status.Paid, Pay("B-101").Payment.Status);
    }

    [Fact]
    public void Load_with_outages_never_pays_twice()
    {
        var report = LoadRun.Run(2000);
        Assert.Equal(2400, report.Requests);
        Assert.Equal(2000, report.Payments);
        Assert.Equal(0, report.DoublePayments);
        Assert.Equal(400, report.RepeatsAbsorbed);
        Assert.True(report.Matches);
        Assert.True(report.LedgerBalanced);
    }
}

public class ApiTests(WebApplicationFactory<Program> factory) : IClassFixture<WebApplicationFactory<Program>>
{
    [Fact]
    public async Task Health_state_pay_and_validation()
    {
        var client = factory.CreateClient();
        Assert.Equal(HttpStatusCode.OK, (await client.GetAsync("/health")).StatusCode);

        var paid = await client.PostAsJsonAsync("/api/pay", new { billId = "B-101", product = "bill-pay", rail = "bank", approved = false });
        Assert.Contains("\"Paid\"", await paid.Content.ReadAsStringAsync());
        Assert.Contains("\"matches\":true", await client.GetStringAsync("/api/state"));

        var bad = await client.PostAsJsonAsync("/api/products", new { name = "x", markets = new[] { "NZ" }, reviewAt = 30, blockAt = 70 });
        Assert.Equal(HttpStatusCode.BadRequest, bad.StatusCode);
        var unknown = await client.PostAsJsonAsync("/api/pay", new { billId = "nope", product = "bill-pay", rail = "bank", approved = false });
        Assert.Equal(HttpStatusCode.NotFound, unknown.StatusCode);
    }
}
