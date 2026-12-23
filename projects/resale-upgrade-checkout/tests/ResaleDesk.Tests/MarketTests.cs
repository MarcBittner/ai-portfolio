using System.Net.Http.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using ResaleDesk.Api;

namespace ResaleDesk.Tests;

public class MarketTests
{
    static Market New() => new(Seed.Inventory());

    static Listing Northline(Market m) => m.Available().First(l => l.Source == Feeds.Northline);

    static BuyRequest Req(Listing l, Scenario s = Scenario.Normal, string key = "k1") => new(l.Id, l.PriceCents, key, s);

    [Fact]
    public void Feeds_merge_to_one_listing_per_seat()
    {
        var intake = Seed.Inventory();
        Assert.Equal(intake.Listings.Count, intake.Listings.Select(l => l.SeatKey).Distinct().Count());
        Assert.Equal(Feeds.BoxOffice, intake.Listings.Single(l => l.SeatKey == "101-D-7").Source);
        Assert.Equal(11900, intake.Listings.Single(l => l.SeatKey == "115-G-4").PriceCents);
        Assert.Contains(intake.Rejected, r => r.Reason.StartsWith("Stale"));
        Assert.Equal(2, intake.Rejected.Count(r => r.Reason.StartsWith("Unreadable")));
    }

    [Fact]
    public void Purchase_captures_once_and_a_repeat_is_replayed()
    {
        var m = New();
        var l = Northline(m);
        var first = m.Buy(Req(l));
        var again = m.Buy(Req(l));
        Assert.Equal("confirmed", first.Order.Status);
        Assert.True(again.Replayed);
        Assert.Single(m.Ledger(), x => x.Action == "captured");
    }

    [Theory]
    [InlineData(Scenario.SoldElsewhere, "rejected")]
    [InlineData(Scenario.PriceChanged, "price changed")]
    [InlineData(Scenario.CardDeclined, "declined")]
    public void Failed_checkout_takes_no_money_and_leaves_no_hold(Scenario scenario, string status)
    {
        var m = New();
        Assert.Equal(status, m.Buy(Req(Northline(m), scenario)).Order.Status);
        Assert.DoesNotContain(m.Ledger(), x => x.Action == "captured");
        Assert.Equal(new Checks(0, 0, 0, 0), m.Check());
    }

    [Theory]
    [InlineData(Scenario.ConfirmTimeoutBooked, "confirmed", "captured")]
    [InlineData(Scenario.ConfirmTimeoutNotBooked, "voided", "voided")]
    public void Timeout_stays_open_until_reconciled(Scenario scenario, string status, string money)
    {
        var m = New();
        var l = Northline(m);
        var pending = m.Buy(Req(l, scenario));
        Assert.Equal("pending", pending.Order.Status);
        Assert.Equal(1, m.Check().OpenHolds);
        Assert.DoesNotContain(m.Available(), x => x.Id == l.Id);

        Assert.Equal(status, m.Reconcile(pending.Order.Id)!.Order.Status);
        Assert.Contains(m.Ledger(), x => x.Action == money);
        Assert.Equal(new Checks(0, 0, 0, 0), m.Check());
        Assert.Null(m.Reconcile(pending.Order.Id));
    }

    [Fact]
    public void Upgrade_charges_the_difference_and_returns_the_old_seat()
    {
        var m = New();
        var old = m.Mine;
        var offer = m.Offers(48)[0];
        var r = m.Upgrade(new(offer.SeatKey, offer.UpgradeCents, "u1", 48));
        Assert.Equal("confirmed", r.Order.Status);
        Assert.Equal(offer.UpgradeCents, r.Order.ChargeCents);
        Assert.Equal(offer.SeatKey, m.Mine.SeatKey);
        Assert.Contains(m.Available(), l => l.SeatKey == old.SeatKey);
        Assert.Equal(new Checks(0, 0, 0, 0), m.Check());
    }

    [Fact]
    public void Declined_upgrade_keeps_the_old_seat()
    {
        var m = New();
        var old = m.Mine;
        var offer = m.Offers(48)[0];
        var r = m.Upgrade(new(offer.SeatKey, offer.UpgradeCents, "u1", 48, Scenario.CardDeclined));
        Assert.Equal("declined", r.Order.Status);
        Assert.Equal(old, m.Mine);
        Assert.Contains(m.Available(), l => l.SeatKey == offer.SeatKey);
    }

    [Fact]
    public void Upgrade_prices_fall_as_the_show_gets_closer()
    {
        var m = New();
        Assert.True(m.Offers(1)[0].UpgradeCents < m.Offers(48)[0].UpgradeCents);
    }

    [Fact]
    public async Task Holding_seats_stops_the_oversell()
    {
        var held = await Rush.Run(new(500, 40, true));
        var unheld = await Rush.Run(new(500, 40, false));
        Assert.Equal(0, held.SeatsSoldTwice);
        Assert.Equal(40, held.TicketsIssued);
        Assert.True(unheld.SeatsSoldTwice > 0);
    }

    [Fact]
    public async Task Api_serves_state_and_checkout()
    {
        await using var app = new WebApplicationFactory<Program>();
        var http = app.CreateClient();
        Assert.True((await http.GetAsync("/health")).IsSuccessStatusCode);
        var l = Seed.Inventory().Listings[0];
        var res = await http.PostAsJsonAsync("/api/checkout", new { listingId = l.Id, expectedPriceCents = l.PriceCents, idempotencyKey = "a", scenario = "Normal" });
        Assert.Contains("\"confirmed\"", await res.Content.ReadAsStringAsync());
    }
}
