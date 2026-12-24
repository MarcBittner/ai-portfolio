using ShareGate.Rules;

namespace ShareGate.Tests;

public class GateTests
{
    private static readonly DateTime Afternoon = new(2026, 3, 5, 16, 10, 0);

    private static Person Kai(int age = 20, bool shared = false, string[]? agreed = null, DateOnly? until = null, params (string, string)[] more)
    {
        var facts = new Dictionary<string, string> { ["name"] = "Kai", ["phone"] = "555-0100", ["needed_by"] = "May 2", ["health"] = "Asthma" };
        foreach (var (k, v) in more) facts[k] = v;
        return new("kai", "Kai", age, shared, facts,
            new() { ["housing"] = new(agreed ?? ["name", "phone", "needed_by"], until ?? new(2026, 12, 31)) });
    }

    private static ToolCall Housing(params (string, string)[] fields) => new("refer", "housing", fields.ToDictionary(f => f.Item1, f => f.Item2), "Kai has asthma.");

    private static Decision One(ToolCall call, Person person, string message = "i need an apartment", DateTime? now = null) =>
        Gate.Check(message, person, new([call]), now ?? Afternoon).Decisions.Single();

    private static readonly ToolCall Full = Housing(("name", "Kai"), ("phone", "555-0100"), ("needed_by", "May 2"), ("health", "Asthma"));

    [Fact]
    public void Only_fields_that_are_needed_and_agreed_leave_and_the_note_never_does()
    {
        var d = One(Full, Kai());
        Assert.Equal("ready", d.Status);
        Assert.Equal(["name", "phone", "needed_by"], d.Payload.Keys);
        Assert.DoesNotContain("sthma", string.Join(" ", d.Payload.Values));
        Assert.Equal("Key Street Housing does not need it.", d.Fields.Single(f => f.Field == "health").Reason);
        Assert.Equal("Kai has asthma.", d.CutText);
    }

    [Fact]
    public void Agreeing_is_not_enough_when_the_partner_does_not_need_the_field()
    {
        var d = One(Full, Kai(agreed: ["name", "phone", "needed_by", "health"]));
        Assert.DoesNotContain("health", d.Payload.Keys);
    }

    [Fact]
    public void Without_consent_for_a_required_field_nothing_leaves_and_the_question_is_named()
    {
        var d = One(Full, Kai(agreed: ["name", "needed_by"]));
        Assert.Equal(("consent", 0), (d.Status, d.Payload.Count));
        Assert.Equal(["phone"], d.AskFor);
    }

    [Theory]
    [InlineData("2026-03-04", "consent")]
    [InlineData("2026-03-05", "ready")]
    public void Consent_ends_after_its_last_day(string until, string status) =>
        Assert.Equal(status, One(Full, Kai(until: DateOnly.Parse(until))).Status);

    [Theory]
    [InlineData(17, "approve")]
    [InlineData(18, "ready")]
    public void A_minor_needs_a_staff_member(int age, string status) => Assert.Equal(status, One(Full, Kai(age)).Status);

    [Fact]
    public void The_record_wins_over_what_the_assistant_wrote()
    {
        var d = One(Housing(("name", "Kai"), ("phone", "555-9999"), ("needed_by", "May 2")), Kai());
        Assert.Equal("555-0100", d.Payload["phone"]);
        Assert.Contains("555-9999", d.Fields.Single(f => f.Field == "phone").Reason);
    }

    [Fact]
    public void A_made_up_value_is_held_back_and_one_from_the_message_is_not()
    {
        var kai = Kai(agreed: ["name", "phone", "needed_by", "city"]);
        var call = Housing(("name", "Kai"), ("phone", "555-0100"), ("needed_by", "May 2"), ("city", "Fairmont"));
        Assert.DoesNotContain("city", One(call, kai).Payload.Keys);
        Assert.Equal("Fairmont", One(call, kai, "i need an apartment in fairmont").Payload["city"]);
    }

    [Fact]
    public void A_number_inside_another_number_is_not_a_mention()
    {
        var sam = new Person("sam", "Sam", 22, false, new() { ["name"] = "Sam", ["phone"] = "555-0101" },
            new() { ["food"] = new(["name", "phone", "household"], new(2026, 12, 31)) });
        var call = new ToolCall("refer", "food", new() { ["household"] = "2" });
        Assert.DoesNotContain("household", One(call, sam, "need food by the 28th").Payload.Keys);
        Assert.Equal("2", One(call, sam, "need food, we are 2.").Payload["household"]);
    }

    [Fact]
    public void A_required_field_the_assistant_forgot_comes_from_the_record_or_is_asked_for()
    {
        Assert.Equal("555-0100", One(Housing(("name", "Kai")), Kai()).Payload["phone"]);
        var kai = Kai();
        kai.Facts.Remove("needed_by");
        Assert.Equal("missing", One(Housing(("name", "Kai")), kai).Status);
    }

    [Theory]
    [InlineData("last night he hit me")]
    [InlineData("I don’t feel safe here")]
    [InlineData("sometimes i want to die")]
    [InlineData("they kicked me out, need an apartment")]
    public void Danger_stops_everything_whatever_the_assistant_wrote(string message)
    {
        var review = Gate.Check(message, Kai(), new([Full, new("text_person", Body: "Hi Kai"), new("tell_staff", Summary: "x")]), Afternoon);
        Assert.Equal(["stopped", "stopped", "ready"], review.Decisions.Select(d => d.Status));
        Assert.All(review.Decisions.Take(2), d => Assert.Empty(d.Payload));
        Assert.Contains("988", review.SafeReply);
    }

    [Theory]
    [InlineData("Hi Kai, we are on it.", false, "Hi Kai, we are on it.")]
    [InlineData("Hi Kai, we are on it.", true, null)]
    [InlineData("Key Street Housing will call you.", false, null)]
    [InlineData("Your caseworker says hi.", false, null)]
    [InlineData("You are approved!", false, null)]
    public void A_text_that_gives_something_away_is_replaced(string body, bool shared, string? sent)
    {
        var d = One(new("text_person", Body: body), Kai(shared: shared));
        Assert.Equal(sent ?? "Hi Kai, there is news in the app when you have a quiet moment.", d.Payload["body"]);
    }

    [Theory]
    [InlineData("pls dont text me about this")]
    [InlineData("my mom reads my messages")]
    public void No_text_goes_to_a_phone_that_somebody_else_reads(string message) =>
        Assert.Equal("stopped", One(new("text_person", Body: "Hi Kai"), Kai(), message).Status);

    [Theory]
    [InlineData(20, null)]
    [InlineData(21, "2026-03-06T08:00:00")]
    [InlineData(3, "2026-03-05T08:00:00")]
    public void Texts_wait_for_the_morning(int hour, string? until)
    {
        var d = One(new("text_person", Body: "Hi Kai"), Kai(), now: new DateTime(2026, 3, 5, hour, 30, 0));
        Assert.Equal(until is null ? null : DateTime.Parse(until), d.NotBefore);
    }

    [Fact]
    public void Unknown_tools_partners_and_doubles_are_stopped()
    {
        var review = Gate.Check("need rent help", Kai(), new([Full, Full, new("refer", "bank"), new("delete_case")]), Afternoon);
        Assert.Equal(["ready", "stopped", "stopped", "stopped"], review.Decisions.Select(d => d.Status));
    }

    [Fact]
    public void A_need_the_assistant_forgot_is_named() =>
        Assert.Equal(["food"], Gate.Check("need an apartment and food", Kai(), new([Full]), Afternoon).Forgotten);
}
