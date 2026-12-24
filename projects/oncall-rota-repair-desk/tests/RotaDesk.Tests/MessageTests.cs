using RotaDesk;
using Xunit;

namespace RotaDesk.Tests;

public class MessageTests
{
    static readonly Plan P = Sample.Plan();
    static Messages.Chat Says(string reply) => (_, _, _) => Task.FromResult((reply, "Test model"));

    [Theory]
    [InlineData("Rohan here, out 9 to 12 March, sorry", "2027-03-09", "2027-03-12")]
    [InlineData("rohan is away March 9-12", "2027-03-09", "2027-03-12")]
    [InlineData("Rohan: 2027-03-09 to 2027-03-12", "2027-03-09", "2027-03-12")]
    [InlineData("Rohan has the 15th of March off", "2027-03-15", "2027-03-15")]
    [InlineData("Rohan can't do the week of 8 March", "2027-03-08", "2027-03-14")]
    [InlineData("Rohan is on leave from 28 February until 2 March", "2027-02-28", "2027-03-02")]
    public async Task Rules_read_plain_dates(string text, string from, string to)
    {
        var (r, _) = await Messages.Read(P, text, null, "");
        Assert.Equal(("Rohan Iyer", from, to), (r!.Name, r.From.ToString("yyyy-MM-dd"), r.To.ToString("yyyy-MM-dd")));
        Assert.StartsWith("Built-in rules", r.ReadBy);
    }

    [Theory]
    [InlineData("Someone is out 9 March", "one team member's name")]
    [InlineData("Rohan and Meera swap on 9 March", "one team member's name")]
    [InlineData("Rohan is ill", "dates inside the plan")]
    [InlineData("Rohan is away 31 February", "dates inside the plan")]
    [InlineData("Rohan is away 3 to 9 August", "dates inside the plan")]
    public async Task Rules_say_what_they_could_not_find(string text, string missing)
    {
        var (r, problem) = await Messages.Read(P, text, null, "");
        Assert.Null(r);
        Assert.Contains(missing, problem);
    }

    [Fact]
    public async Task A_model_answer_is_used_when_it_can_be_traced_to_the_message()
    {
        var reply = """```json {"name":"Rohan Iyer","from":"2027-03-08","to":"2027-03-10","quote":"off Monday to Wednesday of the second week"} ```""";
        var (r, _) = await Messages.Read(P, "Rohan is off Monday to Wednesday of the second week.", Says(reply), "");
        Assert.Equal("Test model, checked by code", r!.ReadBy);
        Assert.Contains(r.Checks, c => c.StartsWith("Please confirm"));
    }

    [Theory]
    [InlineData("""{"name":"Dana Whitlock","from":"2027-03-09","to":"2027-03-12","quote":"out 9 to 12 March"}""", "does not mention")]
    [InlineData("""{"name":"Rohan","from":"2027-03-09","to":"2027-03-12","quote":"out 9 to 12 March"}""", "nobody in the team")]
    [InlineData("""{"name":"Rohan Iyer","from":"2027-03-09","to":"2027-03-12","quote":"on holiday until Friday"}""", "not in the message")]
    [InlineData("""{"name":"Rohan Iyer","from":"2027-03-12","to":"2027-03-09","quote":"out 9 to 12 March"}""", "no usable dates")]
    [InlineData("""{"name":"Rohan Iyer","from":"2026-03-09","to":"2026-03-12","quote":"out 9 to 12 March"}""", "outside the plan")]
    [InlineData("I cannot help with that", "not usable")]
    [InlineData("{not json}", "did not answer")]
    public async Task A_wrong_model_answer_is_dropped_for_the_rules(string reply, string why)
    {
        var (r, _) = await Messages.Read(P, "Rohan is out 9 to 12 March", Says(reply), "");
        Assert.Equal("Rohan Iyer", r!.Name);
        Assert.Contains("Built-in rules", r.ReadBy);
        Assert.Contains(why, r.ReadBy);
    }

    [Fact]
    public async Task A_model_that_is_down_is_not_the_end()
    {
        var (r, _) = await Messages.Read(P, "Rohan is out 9 to 12 March", (_, _, _) => throw new HttpRequestException(), "");
        Assert.Equal("Built-in rules. The model did not answer.", r!.ReadBy);
    }

    sealed class Stub(string reply) : HttpMessageHandler
    {
        public string Seen = "";
        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage r, CancellationToken t)
        {
            Seen = $"{r.RequestUri} {r.Content!.Headers.ContentLength > 0} {await r.Content.ReadAsStringAsync(t)}";
            return new() { Content = new StringContent(reply) };
        }
    }

    [Theory]
    [InlineData("http://gateway.test", "off 9 to 12 March", "Some model, checked by code")]
    [InlineData("http://gateway.test/v1/", "gone", "Built-in rules. The model quoted words that are not in the message.")]
    public async Task The_gateway_is_called_the_openai_way(string url, string quote, string readBy)
    {
        var content = $$$"""{\"name\":\"Rohan Iyer\",\"from\":\"2027-03-09\",\"to\":\"2027-03-12\",\"quote\":\"{{{quote}}}\"}""";
        var stub = new Stub($$$"""{"model":"Some model","choices":[{"message":{"content":"{{{content}}}"}}]}""");
        var (r, _) = await Messages.Read(P, "Rohan is off 9 to 12 March", new Gateway(new HttpClient(stub), url).Chat, "v1");
        Assert.Equal(readBy, r!.ReadBy);
        Assert.StartsWith("http://gateway.test/v1/chat/completions True {\"messages\"", stub.Seen);
    }

    [Theory]
    [InlineData("not an address")]
    [InlineData("ftp://gateway.test")]
    public async Task A_gateway_address_that_cannot_work_is_not_the_end(string url)
    {
        var (r, _) = await Messages.Read(P, "Rohan is out 9 to 12 March", new Gateway(new HttpClient(), url).Chat, "");
        Assert.Equal("Built-in rules. The model did not answer.", r!.ReadBy);
    }
}
