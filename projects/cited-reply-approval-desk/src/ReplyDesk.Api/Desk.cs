namespace ReplyDesk;

public sealed record ReplyRequest(string? CaseId, string? Text, int Failures = 0);

public static class Desk
{
    public static string? Validate(ReplyRequest req)
    {
        if (Data.Find(req.CaseId) is null) return "caseId is not one of the questions";
        if (string.IsNullOrWhiteSpace(req.Text) || req.Text.Length > 1000) return "text must be 1-1000 characters";
        if (req.Failures is < 0 or > Delivery.MaxAttempts) return $"failures must be 0-{Delivery.MaxAttempts}";
        return null;
    }

    // Checked again here: what the browser says passed is not trusted.
    public static async Task<(Verdict, DeliveryResult?)> Send(ReplyRequest req)
    {
        var verdict = Checks.Run(Checks.Sentences(req.Text!));
        if (!verdict.Ok) return (verdict, null);
        var message = new ReplyApproved(Delivery.IdFor(req.CaseId!, req.Text!), req.CaseId!, req.Text!);
        return (verdict, await Delivery.Run(message, req.Failures));
    }
}
