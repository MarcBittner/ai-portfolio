using System.Security.Cryptography;
using System.Text;
using System.Threading.Channels;

namespace ReplyDesk;

public sealed record ReplyApproved(string MessageId, string CaseId, string Text);
public sealed record DeliveryResult(string MessageId, bool Delivered, bool DeadLettered, int Sends, string[] Log);

// An in-memory stand-in for a message broker, built fresh for each request.
public static class Delivery
{
    public const int MaxAttempts = 3;

    public static string IdFor(string caseId, string text) =>
        Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(caseId + "\n" + text)))[..12].ToLowerInvariant();

    public static async Task<DeliveryResult> Run(ReplyApproved message, int failures)
    {
        var queue = Channel.CreateUnbounded<(ReplyApproved Message, int Attempt)>();
        var log = new List<string>();
        var handled = new HashSet<string>();
        var sends = 0;
        var dead = false;
        log.Add($"Published reply.approved, message {message.MessageId}.");
        queue.Writer.TryWrite((message, 1));
        // The broker may hand over a message twice; this is the second copy.
        queue.Writer.TryWrite((message, 1));
        while (queue.Reader.TryRead(out var item))
        {
            await Task.Yield();
            if (handled.Contains(item.Message.MessageId)) { log.Add("Second copy arrived: already handled, ignored."); continue; }
            if (item.Attempt <= failures)
            {
                log.Add($"Attempt {item.Attempt}: the mail service did not answer.");
                if (item.Attempt < MaxAttempts) queue.Writer.TryWrite((item.Message, item.Attempt + 1));
                else { handled.Add(item.Message.MessageId); dead = true; log.Add("Gave up: moved to the dead-letter list for a person."); }
                continue;
            }
            handled.Add(item.Message.MessageId);
            sends++;
            log.Add($"Attempt {item.Attempt}: reply sent (nothing really leaves this demo).");
        }
        return new(message.MessageId, sends > 0, dead, sends, [.. log]);
    }
}
