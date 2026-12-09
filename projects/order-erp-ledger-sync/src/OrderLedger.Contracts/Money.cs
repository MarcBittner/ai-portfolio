using System;
using System.Collections.Generic;

namespace OrderLedger.Contracts
{
    public sealed record JournalLine(string Account, long DebitCents, long CreditCents);

    public static class Accounts
    {
        public const string Receivable = "1200";
        public const string TaxPayable = "2200";
        public const string Revenue = "4000";
    }

    public static class OrderMath
    {
        public const int TaxBasisPoints = 825;

        // Integer half-up, identical to the expression in dbo.usp_PlaceOrder.
        public static long Tax(long subtotalCents) => (subtotalCents * TaxBasisPoints + 5000) / 10000;

        public static string ExternalRef(long orderId) => "ORD-" + orderId;

        public static long? OrderIdOf(string externalRef) =>
            externalRef.StartsWith("ORD-", StringComparison.Ordinal) && long.TryParse(externalRef.Substring(4), out var id) ? id : (long?)null;

        public static List<JournalLine> Journal(long subtotalCents, long taxCents) => new List<JournalLine>
        {
            new JournalLine(Accounts.Receivable, subtotalCents + taxCents, 0),
            new JournalLine(Accounts.Revenue, 0, subtotalCents),
            new JournalLine(Accounts.TaxPayable, 0, taxCents),
        };
    }
}
