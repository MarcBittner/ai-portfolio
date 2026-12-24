using ShareGate.Rules;

namespace ShareGate.Tests;

public sealed class OutboxTests : IDisposable
{
    private const string Me = "visitor-1";
    private readonly string _file = Path.Combine(Path.GetTempPath(), $"gate-{Guid.NewGuid():n}.db");
    private Store _store;
    private Outbox _outbox;

    public OutboxTests() => (_store, _outbox) = Open();

    private (Store, Outbox) Open()
    {
        var s = new Store(_file);
        return (s, new Outbox(s));
    }

    public void Dispose()
    {
        Microsoft.Data.Sqlite.SqliteConnection.ClearAllPools();
        foreach (var f in Directory.GetFiles(Path.GetTempPath(), Path.GetFileName(_file) + "*")) File.Delete(f);
    }

    private void Mode(string mode) => _store.Save(Me, _store.Desk(Me) with { PartnerMode = mode });

    private void SendMaya(string visitor = Me)
    {
        var c = Samples.All.Cases[0];
        var person = _store.Desk(visitor).People["maya"];
        _outbox.Send(visitor, person, Gate.Check(c.Message, person, c.Draft, _store.Desk(visitor).Now).Decisions[0]);
    }

    private void Withdraw()
    {
        var desk = _store.Desk(Me);
        _store.Save(Me, desk with { People = new(desk.People) { ["maya"] = desk.People["maya"] with { Consents = [] } } });
    }

    private Outgoing Only => _store.Outbox(Me).Single();

    [Fact]
    public void A_lost_answer_is_tried_again_with_the_same_key_and_the_partner_counts_one_person()
    {
        SendMaya();
        Assert.Equal(("unsure", 1), (Only.Status, Only.Tries));
        Assert.True(_outbox.PassTime(Me));
        Assert.Equal(("delivered", 2), (Only.Status, Only.Tries));
        var there = _store.Inbox(Me).Single();
        Assert.Equal((2, Only.Key), (there.Deliveries, there.Key));
        Assert.Equal(["city", "name", "needed_by", "phone"], there.Payload.Keys.Order());
    }

    [Fact]
    public void Consent_withdrawn_after_a_lost_answer_stops_the_retry_and_asks_for_deletion()
    {
        SendMaya();
        Withdraw();
        _outbox.PassTime(Me);
        Assert.Equal("recall", Only.Status);
        Assert.Contains("have it deleted", Only.History[^1].Text);
        Assert.Equal(1, _store.Inbox(Me).Single().Deliveries);
        Assert.False(_outbox.PassTime(Me));
        Assert.True(_outbox.Close(Me, Only.Id));
        Assert.False(_outbox.Close(Me, Only.Id));
        Assert.Equal("closed", Only.Status);
    }

    [Fact]
    public void A_partner_that_stays_down_ends_as_a_phone_call_after_four_tries()
    {
        Mode("down");
        SendMaya();
        while (_outbox.PassTime(Me)) { }
        Assert.Equal(("call", 4), (Only.Status, Only.Tries));
        Assert.Empty(_store.Inbox(Me));
        Assert.Equal(new DateTime(2026, 3, 5, 18, 45, 0), _store.Desk(Me).Now); // 16:10 + 5 + 30 + 120 minutes
        Mode("works");
        SendMaya();
        Assert.Equal("delivered", Only.Status);
    }

    [Fact]
    public void Ten_presses_at_once_make_one_referral()
    {
        Mode("works");
        Parallel.For(0, 10, _ => SendMaya());
        Assert.Equal(1, Only.Tries);
        Assert.Equal(1, _store.Inbox(Me).Single().Deliveries);
    }

    [Fact]
    public void After_a_restart_the_retry_still_happens()
    {
        SendMaya();
        (_store, _outbox) = Open();
        _outbox.PassTime(Me);
        Assert.Equal("delivered", Only.Status);
    }

    [Fact]
    public void Visitors_do_not_see_each_other()
    {
        SendMaya("visitor-2");
        Assert.Empty(_store.Outbox(Me));
        _store.Reset(Me);
        Assert.Single(_store.Outbox("visitor-2"));
    }

    [Fact]
    public void A_night_text_waits_for_the_morning()
    {
        var night = new DateTime(2026, 3, 5, 22, 0, 0);
        _store.Save(Me, _store.Desk(Me) with { Now = night });
        var dre = _store.Desk(Me).People["dre"];
        _outbox.Send(Me, dre, Gate.Check("hi", dre, new([new("text_person", Body: "Hi Dre")]), night).Decisions[0]);
        Assert.Equal("waiting", Only.Status);
        _outbox.PassTime(Me);
        Assert.Equal(("delivered", new DateTime(2026, 3, 6, 8, 0, 0)), (Only.Status, _store.Desk(Me).Now));
    }
}
