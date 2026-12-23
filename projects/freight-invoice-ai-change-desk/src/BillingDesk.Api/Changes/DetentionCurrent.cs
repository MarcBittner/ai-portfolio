namespace BillingDesk.Api.Changes;

public sealed class DetentionCurrent : IDetention
{
    public decimal Charge(Invoice invoice)
    {
        decimal free;
        if (invoice.Refrigerated) free = 1m;
        else free = 2m;

        if (invoice.WaitHours > free)
        {
            return Math.Ceiling(invoice.WaitHours - free) * 60m;
        }
        return 0m;
    }
}
