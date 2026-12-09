using System;
using System.Linq;
using System.Text;
using OrderLedger.Contracts;

// Runs the shared contracts library on the real .NET Framework 4.8 runtime (Windows CI job) and exits non-zero on any failed check.
internal static class Program
{
    static int failures;

    static void Check(string name, bool ok)
    {
        Console.WriteLine((ok ? "PASS " : "FAIL ") + name);
        if (!ok) failures++;
    }

    static int Main()
    {
        Console.WriteLine("Runtime: " + System.Runtime.InteropServices.RuntimeInformation.FrameworkDescription);
        Check("running on .NET Framework", System.Runtime.InteropServices.RuntimeInformation.FrameworkDescription.StartsWith(".NET Framework", StringComparison.Ordinal));
        Check("tax 8.25% half-up", OrderMath.Tax(3700) == 305 && OrderMath.Tax(1850) == 153);
        var body = Encoding.UTF8.GetBytes("The quick brown fox jumps over the lazy dog");
        Check("HMAC-SHA256 vector", WebhookSignature.Sign("key", body) == Convert.ToBase64String(new byte[] { 0xf7, 0xbc, 0x83, 0xf4, 0x30, 0x53, 0x84, 0x24, 0xb1, 0x32, 0x98, 0xe6, 0xaa, 0x6f, 0xb1, 0x43, 0xef, 0x4d, 0x59, 0xa1, 0x49, 0x46, 0x17, 0x59, 0x97, 0x47, 0x9d, 0xbc, 0x2d, 0x1a, 0x3c, 0xd8 }));
        var batch = JdeF0911.Build(new[] { ("D1", "ORD-7", new DateTime(2026, 12, 9, 0, 0, 0, DateTimeKind.Utc), (System.Collections.Generic.IReadOnlyList<JournalLine>)OrderMath.Journal(3700, 305)) }, GlAccountMap.Default(), "B261209");
        Check("F0911 batch balances", batch.RowCount == 3 && batch.DebitTotal == batch.CreditTotal && batch.Rows.Sum(r => decimal.Parse(r.VNAA, System.Globalization.CultureInfo.InvariantCulture)) == 0m);
        Check("Julian date 126343", batch.Rows[0].VNDGJ == 126343);
        return failures == 0 ? 0 : 1;
    }
}
