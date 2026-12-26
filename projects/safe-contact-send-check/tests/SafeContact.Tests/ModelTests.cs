using SafeContact.Domain;

namespace SafeContact.Tests;

public class ModelTests
{
    const string Text = "mrs k picks up whatever comes thru on here. need a ride friday";

    [Fact]
    public void A_model_limit_with_a_true_quote_is_added()
    {
        var read = ModelCheck.Merge(Text, MessageReader.Read(Text),
            """{"limits":[{"kind":"phone_off","value":"","quote":"picks up whatever comes thru on here"}]}""", out var rejected);
        Assert.Equal("phone_off", Assert.Single(read.Limits).Kind);
        Assert.Empty(rejected);
    }

    [Theory]
    [InlineData("""{"limits":[{"kind":"phone_off","value":"","quote":"she reads my texts"}]}""")]
    [InlineData("""{"limits":[{"kind":"fine_to_send","value":"","quote":"need a ride friday"}]}""")]
    [InlineData("""{"limits":[{"kind":"text_until","value":"25:99","quote":"need a ride friday"}]}""")]
    [InlineData("""{"limits":[{"kind":"text_until","value":"20:00","quote":"need a ride friday"}]}""")]
    [InlineData("""{"limits":[{"kind":"keep_from","value":"landlord","quote":"need a ride friday"}]}""")]
    public void An_invented_quote_kind_or_value_is_thrown_out(string reply)
    {
        var read = ModelCheck.Merge(Text, MessageReader.Read(Text), reply, out var rejected);
        Assert.Empty(read.Limits);
        Assert.Single(rejected);
    }

    [Fact]
    public void The_model_cannot_release_anything()
    {
        const string text = "is anyone gonna see this on my phone?";
        var read = ModelCheck.Merge(text, MessageReader.Read(text),
            """{"limits":[{"kind":"phone_ok","value":"","quote":"on my phone"},{"kind":"email_ok","value":"","quote":"on my phone"}]}""", out var rejected);
        Assert.Empty(read.Permissions);
        Assert.NotEmpty(read.Unread);
        Assert.Equal(2, rejected.Count);
    }

    [Theory]
    [InlineData("not json")]
    [InlineData("[]")]
    [InlineData("""{"limits":"none"}""")]
    [InlineData("""{"limits":[7,null,{"kind":3}]}""")]
    public void A_broken_reply_leaves_the_rules_answer(string reply)
    {
        const string text = "dont text me";
        var read = ModelCheck.Merge(text, MessageReader.Read(text), reply, out _);
        Assert.Equal("phone_off", Assert.Single(read.Limits).Kind);
    }

    [Theory]
    [InlineData("Hi Rio, a bed at the shelter is ready.", "shelter")]
    [InlineData("Hi Rio, your CASEWORKER agreed.", "caseworker")]
    [InlineData("Hi Rio, news from Juniper\u200b Row", "juniper row")]
    [InlineData("Hi Rio, I promise this works out.", "promise")]
    [InlineData("Hi Rio, look at www.example.org", "link")]
    [InlineData("   ", "empty")]
    public void Wording_that_says_too_much_is_refused(string draft, string because) =>
        Assert.Contains(WordingCheck.Problems(draft), p => p.Contains(because, StringComparison.OrdinalIgnoreCase));

    [Fact]
    public void The_template_passes_its_own_check() => Assert.Empty(WordingCheck.Problems(Seed.Wording));

    [Fact]
    public void Wording_over_160_characters_with_the_stop_line_is_refused() =>
        Assert.NotEmpty(WordingCheck.Problems("Hi Rio, " + new string('a', 150)));
}
