using System;

namespace Underwriting.Contracts
{
    /// <summary>Money is integer cents; ratios are decimal. No binary floating point.</summary>
    public static class Calculations
    {
        public const int RatioDecimals = 4;
        public const int MaxTermMonths = 600;

        /// <summary>Level payment of an amortising loan, rounded up to the next cent so affordability is never understated.</summary>
        public static long MonthlyPaymentCents(long principalCents, int aprBps, int termMonths)
        {
            if (principalCents <= 0) throw new ArgumentOutOfRangeException(nameof(principalCents));
            if (termMonths <= 0 || termMonths > MaxTermMonths) throw new ArgumentOutOfRangeException(nameof(termMonths));
            if (aprBps < 0 || aprBps > 10_000) throw new ArgumentOutOfRangeException(nameof(aprBps));
            if (aprBps == 0) return (long)Math.Ceiling((decimal)principalCents / termMonths);

            var rate = aprBps / 120_000m;
            // Discount factor (1+r)^-n: stays within (0, 1], so no term or rate can overflow decimal.
            var discount = 1m;
            for (var i = 0; i < termMonths; i++) discount /= 1m + rate;
            return (long)Math.Ceiling(principalCents * rate / (1m - discount));
        }

        /// <summary>Half-up to four places (0.43005 becomes 0.4301). Null when the denominator is not positive.</summary>
        public static decimal? Ratio(long numerator, long denominator) =>
            denominator <= 0 ? (decimal?)null : Math.Round((decimal)numerator / denominator, RatioDecimals, MidpointRounding.AwayFromZero);
    }
}
