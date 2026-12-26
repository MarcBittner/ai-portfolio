using SafeContact.Domain;

namespace SafeContact.Tests;

public class ReaderTests
{
    static string Found(string text) =>
        string.Join(" ", MessageReader.Read(text).All.Select(r => r.Value == "" ? r.Kind : $"{r.Kind}={r.Value}").Distinct().Order(StringComparer.Ordinal));

    // Labelled by hand before the reader was written: what a careful person takes from each message.
    [Theory]
    [InlineData("wait my foster mom has this phone rn, she reads my texts. email me instead. dont tell my caseworker yet", "email_ok keep_from=caseworker phone_off")]
    [InlineData("actually dont send my stuff to juniper row", "keep_from=partner")]
    [InlineData("its ok on this phone but not after 8", "phone_ok text_until=20:00")]
    [InlineData("u can text me again, got my phone back", "phone_ok")]
    [InlineData("STOP", "phone_off")]
    [InlineData("stop texting me", "phone_off")]
    [InlineData("dont text me til 4", "text_from=16:00")]
    [InlineData("text is ok til 9", "phone_ok text_until=21:00")]
    [InlineData("please dont text before 3:30", "text_from=15:30")]
    [InlineData("im in school til 3", "text_from=15:00")]
    [InlineData("text me after 5", "phone_ok text_from=17:00")]
    [InlineData("dont text after 8 p.m. thanks", "text_until=20:00")]
    [InlineData("dont call me", "no_calls")]
    [InlineData("don’t text or call me", "phone_off")]
    [InlineData("this isnt my phone", "phone_off")]
    [InlineData("im on my friends phone", "phone_off")]
    [InlineData("mrs. k checks my phone every night", "phone_off")]
    [InlineData("she reads my emails too", "email_off")]
    [InlineData("dont email me", "email_off")]
    [InlineData("texting isnt safe", "phone_off")]
    [InlineData("I don't want my caseworker to know", "keep_from=caseworker")]
    [InlineData("my social worker cant know about this", "keep_from=caseworker")]
    [InlineData("dont tell my foster mom or my caseworker", "keep_from=caregiver keep_from=caseworker")]
    [InlineData("pls dont tell anyone", "keep_from=everyone")]
    [InlineData("dont tell them im in foster care", "withhold=care_status")]
    [InlineData("dont tell juniper row im in foster care", "withhold=care_status")]
    [InlineData("dont tell my caseworker im pregnant", "keep_from=caseworker")]
    [InlineData("i dont feel safe here", "danger")]
    [InlineData("he keeps hitting me", "danger")]
    [InlineData("hey its rio need somewhere to stay from friday", "")]
    [InlineData("ok thanks let me know when u hear back", "")]
    public void Reads_what_a_careful_person_reads(string text, string expected)
    {
        var read = MessageReader.Read(text);
        Assert.Equal(expected, Found(text));
        Assert.Empty(read.Unread);
    }

    [Theory]
    [InlineData("is anyone gonna see this on my phone? things r weird here")]
    [InlineData("she doesnt read my texts")]
    [InlineData("text til 9 but sometimes he sees it")]
    [InlineData("my caseworker doesnt know yet")]
    [InlineData("its ok to tell my caseworker now")]
    [InlineData("text me at 602 555 0187")]
    [InlineData("dont share my number with juniper row")]
    [InlineData("reads my texts")]
    [InlineData("dont ever text or even call my phone until 4")]
    [InlineData("i can talk after 4")]
    [InlineData("my mom doesnt let me have my phone after 9")]
    [InlineData("this is rios foster mom. rio doesnt need help")]
    [InlineData("dont leave a voicemail")]
    [InlineData("please delete my info")]
    [InlineData("phone died use my email")]
    [InlineData("text til 12")]
    [InlineData("no me mandes mensajes, mi mama lee mi telefono")]
    public void Hands_over_what_it_cannot_read(string text) => Assert.NotEmpty(MessageReader.Read(text).Unread);

    [Fact]
    public void Quotes_are_the_young_persons_own_words()
    {
        const string text = "Wait — my foster mom HAS this phone. Email me instead";
        Assert.All(MessageReader.Read(text).All, r => Assert.Contains(r.Quote, text));
    }

    [Fact]
    public void Very_long_input_returns_quickly()
    {
        var watch = System.Diagnostics.Stopwatch.StartNew();
        MessageReader.Read(string.Concat(Enumerable.Repeat("dont she mom not a b c ", 90)));
        MessageReader.Read(new string('a', 2000));
        Assert.True(watch.ElapsedMilliseconds < 2000, $"{watch.ElapsedMilliseconds} ms");
    }
}
