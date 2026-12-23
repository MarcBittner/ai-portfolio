namespace BillingDesk.Api.Changes;

public sealed class DetentionDraft : IDetention
{
    const decimal FreeHours = 2m;
    const decimal HourlyRate = 60m;

    public decimal Charge(Invoice invoice) =>
        Math.Max(0m, Math.Floor(invoice.WaitHours - FreeHours)) * HourlyRate;
}
