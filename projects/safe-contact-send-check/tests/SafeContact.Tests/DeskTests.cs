using SafeContact.Domain;

namespace SafeContact.Tests;

public class DeskTests
{
    const string First = "wait my foster mom has this phone rn, she reads my texts. email me instead. dont tell my caseworker yet";

    static Desk Fresh() => Seed.NewDesk();
    static Desk After(params string[] messages)
    {
        var d = Fresh();
        foreach (var m in messages) d.Receive(m, MessageReader.Read(m));
        return d;
    }
    static Verdict Now(Desk d, string kind) => d.Judge(d.Items.Last(i => i.Kind == kind));

    // Sends to receivers that behave: what the outbox does when nothing goes wrong.
    static void SendAll(Desk d, Outcome partner = Outcome.Accepted)
    {
        foreach (var i in d.Claim(DateTime.UtcNow)) d.Finish(i.Id, i.Receiver == "partner" ? partner : Outcome.Accepted);
    }

    [Fact]
    public void Nothing_goes_while_a_newer_message_is_unread()
    {
        var d = Fresh();
        Assert.All(d.Items, i => Assert.Equal("hold", d.Judge(i).State));
        Assert.Empty(d.Claim(DateTime.UtcNow));
    }

    [Fact]
    public void One_message_changes_all_three_things_waiting()
    {
        var d = After(First);
        var note = Now(d, "note");
        Assert.Equal(("send", "email", Seed.Email), (note.State, note.Channel, note.To));
        var referral = Now(d, "referral");
        Assert.Equal("send", referral.State);
        Assert.Contains(Seed.Email, referral.Fields["contact"]);
        Assert.DoesNotContain("0142", string.Join(" ", referral.Fields.Values));
        Assert.Contains("Do not call or text", referral.Fields["contact"]);
        Assert.Equal("stop", Now(d, "update").State);
    }

    [Fact]
    public void Email_is_not_used_unless_the_young_person_asked_for_it()
    {
        var d = After("this isnt my phone");
        Assert.Equal("hold", Now(d, "note").State);
        Assert.Equal("hold", Now(d, "referral").State);
        Assert.Equal("send", Now(d, "update").State);
    }

    [Fact]
    public void A_field_that_was_not_agreed_stays_here()
    {
        var v = Now(After("ok thanks"), "referral");
        Assert.DoesNotContain("care_status", v.Fields.Keys);
        Assert.Contains(v.Withheld, w => w.Field == "care_status");
    }

    [Fact]
    public void Words_beat_a_ticked_box()
    {
        var d = After("dont tell them im in foster care");
        d.SetAgreement(["preferred_name", "need", "contact", "care_status"]);
        Assert.DoesNotContain("care_status", Now(d, "referral").Fields.Keys);
    }

    [Fact]
    public void A_referral_without_a_field_the_partner_needs_is_held()
    {
        var d = After("ok thanks");
        d.SetAgreement(["preferred_name", "need"]);
        Assert.Equal("hold", Now(d, "referral").State);
    }

    [Theory]
    [InlineData("ok thanks", "20:59", "send")]
    [InlineData("ok thanks", "21:00", "wait")]
    [InlineData("ok thanks", "07:59", "wait")]
    [InlineData("ok thanks", "08:00", "send")]
    [InlineData("dont text after 7", "18:59", "send")]
    [InlineData("dont text after 7", "19:00", "wait")]
    [InlineData("dont text me til 4", "15:59", "wait")]
    [InlineData("dont text me til 4", "16:00", "send")]
    public void Text_hours_hold_at_the_minute(string message, string clock, string state)
    {
        var d = After(message);
        d.SetClock(Seed.Start.Date.AddDays(1) + TimeSpan.Parse(clock));
        Assert.Equal(state, Now(d, "note").State);
    }

    [Fact]
    public void The_clock_does_not_run_backwards_past_what_happened()
    {
        var d = After("ok thanks");
        d.SetClock(Seed.Start.AddHours(2));
        SendAll(d);
        Assert.Throws<RuleException>(() => d.SetClock(Seed.Start.AddHours(1)));
    }

    [Fact]
    public void A_wait_names_the_next_open_minute()
    {
        var d = After("dont text me before 3");
        d.SetClock(Seed.Start.Date.AddHours(22));
        Assert.Contains("Fri 13 Mar 15:00", Now(d, "note").Why[0].Text);
    }

    [Fact]
    public void Of_two_limits_the_stricter_one_stays()
    {
        var d = After("dont text after 7", "text is ok til 9");
        d.SetClock(Seed.Start.Date.AddHours(20));
        Assert.Equal("wait", Now(d, "note").State);
    }

    [Fact]
    public void Hours_that_leave_no_time_are_held_for_a_person()
    {
        Assert.Equal("hold", Now(After("dont text after 3", "dont text me til 4"), "note").State);
    }

    [Fact]
    public void Texts_come_back_only_when_a_person_agrees()
    {
        var d = After("this isnt my phone", "u can text me again, got my phone back");
        Assert.Equal("hold", Now(d, "note").State);
        var q = Assert.Single(d.OpenQuestions);
        d.Decide(q.Id, "phone_open");
        Assert.Equal(("send", "text"), (Now(d, "note").State, Now(d, "note").Channel));
    }

    [Fact]
    public void An_unread_sentence_holds_everything_until_a_person_decides()
    {
        var d = After("is anyone gonna see this on my phone?");
        Assert.All(d.Items, i => Assert.Equal("hold", d.Judge(i).State));
        d.Decide(d.OpenQuestions.Single().Id, "nothing");
        Assert.All(d.Items, i => Assert.Equal("send", d.Judge(i).State));
    }

    [Fact]
    public void Danger_holds_everything_until_a_person_has_answered()
    {
        var d = After("he keeps hitting me");
        Assert.All(d.Items, i => Assert.Equal("hold", d.Judge(i).State));
        d.Decide(d.OpenQuestions.Single().Id, "answered");
        Assert.All(d.Items, i => Assert.Equal("send", d.Judge(i).State));
    }

    [Fact]
    public void A_decision_that_does_not_exist_is_refused()
    {
        var d = After("is anyone gonna see this on my phone?");
        Assert.Throws<RuleException>(() => d.Decide(d.OpenQuestions.Single().Id, "whatever"));
        Assert.Throws<RuleException>(() => d.Decide("none", "nothing"));
    }

    [Fact]
    public void A_lost_reply_is_not_sent_again()
    {
        var d = After(First);
        SendAll(d, Outcome.ReplyLost);
        var r = d.Items.Single(i => i.Kind == "referral");
        Assert.Equal("unknown", r.State);
        Assert.Empty(d.Claim(DateTime.UtcNow));
        d.Answer(r.Id, found: true);
        Assert.Equal("sent", r.State);
        Assert.Empty(d.Claim(DateTime.UtcNow));
    }

    [Fact]
    public void When_the_partner_has_nothing_it_goes_back_and_is_judged_again()
    {
        var d = After(First);
        SendAll(d, Outcome.ReplyLost);
        var r = d.Items.Single(i => i.Kind == "referral");
        d.Receive("dont send my stuff to juniper row", MessageReader.Read("dont send my stuff to juniper row"));
        d.Answer(r.Id, found: false);
        Assert.Equal("queued", r.State);
        Assert.Equal("stop", d.Judge(r).State);
    }

    [Fact]
    public void A_refused_connection_stays_in_the_queue_with_the_same_reference()
    {
        var d = After(First);
        var key = d.Items.Single(i => i.Kind == "referral").Reference;
        SendAll(d, Outcome.NotAccepted);
        var again = Assert.Single(d.Claim(DateTime.UtcNow));
        Assert.Equal((key, 2), (again.Reference, again.Attempts));
    }

    [Fact]
    public void A_send_cut_off_by_a_restart_becomes_not_known()
    {
        var d = After(First);
        var t = DateTime.UtcNow;
        Assert.Equal(2, d.Claim(t).Count);
        Assert.Empty(d.Claim(t));
        d.Recover(t.AddSeconds(5));
        Assert.DoesNotContain(d.Items, i => i.State == "unknown");
        d.Recover(t.AddSeconds(31));
        Assert.Equal(2, d.Items.Count(i => i.State == "unknown"));
    }

    [Fact]
    public void A_partner_that_holds_the_phone_number_is_told_to_stop_using_it()
    {
        var d = After("ok thanks");
        SendAll(d);
        Assert.Contains("0142", d.PartnerHolds!["contact"]);
        d.Receive(First, MessageReader.Read(First));
        var c = d.Items.Last();
        Assert.Equal("correction", c.Kind);
        Assert.Contains("Do not call or text", d.Judge(c).Fields["contact"]);
        Assert.DoesNotContain("0142", string.Join(" ", d.Judge(c).Fields.Values));
        SendAll(d);
        Assert.Contains(Seed.Email, d.PartnerHolds!["contact"]);
        Assert.Single(d.Items, i => i.Kind == "correction");
    }

    [Fact]
    public void A_correction_goes_even_while_everything_else_is_held()
    {
        var d = After("ok thanks");
        SendAll(d);
        d.Receive("this isnt my phone. is anyone gonna see this?", MessageReader.Read("this isnt my phone. is anyone gonna see this?"));
        Assert.NotEmpty(d.OpenQuestions);
        Assert.Equal("correction", Assert.Single(d.Claim(DateTime.UtcNow)).Kind);
    }

    [Fact]
    public void Withdrawn_agreement_takes_the_referral_back()
    {
        var d = After("ok thanks");
        SendAll(d);
        d.Receive("actually dont send my stuff to juniper row", MessageReader.Read("actually dont send my stuff to juniper row"));
        SendAll(d);
        Assert.Null(d.PartnerHolds);
        Assert.Equal("withdrawn", d.Items.Single(i => i.Kind == "referral").State);
        Assert.Empty(d.Claim(DateTime.UtcNow));
    }

    [Fact]
    public void A_correction_waits_until_it_is_known_what_the_partner_has()
    {
        var d = After("ok thanks");
        SendAll(d, Outcome.ReplyLost);
        d.Receive(First, MessageReader.Read(First));
        Assert.DoesNotContain(d.Items, i => i.Kind == "correction");
        d.Answer(d.Items.Single(i => i.Kind == "referral").Id, found: true);
        Assert.Contains(d.Items, i => i.Kind == "correction");
    }

    [Fact]
    public void An_unticked_field_is_asked_back()
    {
        var d = After("ok thanks");
        SendAll(d);
        d.SetAgreement(["preferred_name", "need", "contact"]);
        Assert.Contains("County", d.Judge(d.Items.Last()).Fields["remove"]);
    }

    [Fact]
    public void Unsafe_wording_is_not_stored()
    {
        var d = After(First);
        Assert.Throws<RuleException>(() => d.SetWording("Hi Rio, the shelter has a bed", "a person"));
        Assert.Equal(Seed.Wording, d.Wording);
    }
}
