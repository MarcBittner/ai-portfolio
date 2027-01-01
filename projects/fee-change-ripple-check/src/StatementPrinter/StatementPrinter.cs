using FeeChange.Contracts;
using Npgsql;

namespace FeeChange.StatementPrinter;

public sealed class Printer : IBankProgram
{
    private const string Read =
        "SELECT c.account_no, r.label, c.amount_cents FROM fee_charge c JOIN fee_reason r ON r.code = c.reason";

    public string Key => "statements";
    public string Name => "Statement printer";
    public string Job => "Prints the fee line on the customer's statement";
    public IReadOnlyList<string> Reads(Release release) => [Read];

    public static async Task<string> Line(NpgsqlConnection db, AccountNumber numbers, string number) =>
        (await db.Query($"{Read} WHERE c.account_no = $1",
            r => $"{r.GetString(0),-10}|{r.GetString(1),-20}|{r.GetInt32(2) / 100m,8:0.00}", number)).Single();

    /// <summary>The print form has a ten-character box for the account number.</summary>
    public static bool Fits(string line, string number) => line.IndexOf('|') == 10 && line[..10].TrimEnd() == number;
}
