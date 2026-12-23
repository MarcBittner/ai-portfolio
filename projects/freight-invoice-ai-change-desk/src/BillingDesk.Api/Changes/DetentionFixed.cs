namespace BillingDesk.Api.Changes;

public sealed class DetentionFixed : IDetention
{
    const decimal HourlyRate = 60m;

    public decimal Charge(Invoice invoice)
    {
        var free = invoice.Refrigerated ? 1m : 2m;
        return Math.Max(0m, Math.Ceiling(invoice.WaitHours - free)) * HourlyRate;
    }
}
