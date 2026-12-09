using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Text;

namespace OrderLedger.Contracts
{
    public sealed class UnmappedAccountException : Exception
    {
        public UnmappedAccountException(string account) : base("No JD Edwards account mapping for shop account " + account) { Account = account; }
        public string Account { get; }
    }

    public sealed class GlAccountMap
    {
        readonly IReadOnlyDictionary<string, string> map;

        public GlAccountMap(IReadOnlyDictionary<string, string> map) { this.map = map; }

        public static GlAccountMap Default() => new GlAccountMap(new Dictionary<string, string>
        {
            [Accounts.Receivable] = "100.1200",
            [Accounts.Revenue] = "100.4000",
            [Accounts.TaxPayable] = "100.2200",
        });

        public string Ani(string shopAccount) =>
            map.TryGetValue(shopAccount, out var ani) ? ani : throw new UnmappedAccountException(shopAccount);
    }

    // One row of the JD Edwards F0911 Z-file interface (F0911Z1): column names are the VN-prefixed aliases.
    public sealed record F0911Z1Row(
        string VNEDUS, string VNEDBT, string VNEDTN, int VNEDLN, string VNEDTC,
        string VNKCO, string VNDCT, long VNDOC, int VNDGJ, int VNJELN, string VNLT,
        string VNANI, string VNAA, string VNCRCD, string VNEXA);

    public sealed record F0911Batch(string BatchNumber, string BatchType, int RowCount, string DebitTotal, string CreditTotal, IReadOnlyList<F0911Z1Row> Rows);

    public static class JdeF0911
    {
        public const string DocumentType = "JE";
        public const string LedgerType = "AA";
        public const string BatchTypeGeneral = "G";

        // JD Edwards Julian date: 1000 * (year - 1900) + day of year.
        public static int JulianDate(DateTime d) => (d.Year - 1900) * 1000 + d.DayOfYear;

        // JD Edwards carries credits as negative amounts in F0911.
        public static string Amount(long debitCents, long creditCents)
        {
            var cents = debitCents - creditCents;
            return (cents / 100m).ToString("0.00", CultureInfo.InvariantCulture);
        }

        public static F0911Batch Build(
            IEnumerable<(string DocId, string ExternalRef, DateTime PostedAtUtc, IReadOnlyList<JournalLine> Lines)> journals,
            GlAccountMap accounts, string batchNumber, string company = "00100", string user = "ORDERSYNC")
        {
            var rows = new List<F0911Z1Row>();
            long debit = 0, credit = 0;
            var line = 0;
            string? transaction = null;
            // An adjustment shares its sale's transaction number, so line numbers continue across both.
            foreach (var j in journals.OrderBy(j => j.ExternalRef, StringComparer.Ordinal).ThenBy(j => j.DocId, StringComparer.Ordinal))
            {
                if (j.ExternalRef != transaction) { transaction = j.ExternalRef; line = 0; }
                var docNo = OrderMath.OrderIdOf(j.ExternalRef) ?? 0;
                foreach (var l in j.Lines)
                {
                    line++;
                    debit += l.DebitCents;
                    credit += l.CreditCents;
                    rows.Add(new F0911Z1Row(user, batchNumber, j.ExternalRef, line, "A", company, DocumentType, docNo,
                        JulianDate(j.PostedAtUtc), line, LedgerType, accounts.Ani(l.Account), Amount(l.DebitCents, l.CreditCents), "USD", j.ExternalRef));
                }
            }
            return new F0911Batch(batchNumber, BatchTypeGeneral, rows.Count,
                (debit / 100m).ToString("0.00", CultureInfo.InvariantCulture), (credit / 100m).ToString("0.00", CultureInfo.InvariantCulture), rows);
        }

        public static string ToCsv(F0911Batch b)
        {
            var sb = new StringBuilder("VNEDUS,VNEDBT,VNEDTN,VNEDLN,VNEDTC,VNKCO,VNDCT,VNDOC,VNDGJ,VNJELN,VNLT,VNANI,VNAA,VNCRCD,VNEXA\n");
            foreach (var r in b.Rows)
                sb.Append(string.Join(",", r.VNEDUS, r.VNEDBT, r.VNEDTN, r.VNEDLN, r.VNEDTC, r.VNKCO, r.VNDCT, r.VNDOC, r.VNDGJ, r.VNJELN, r.VNLT, r.VNANI, r.VNAA, r.VNCRCD, r.VNEXA)).Append('\n');
            return sb.ToString();
        }
    }
}
