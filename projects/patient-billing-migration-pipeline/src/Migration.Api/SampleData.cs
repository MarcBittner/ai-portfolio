using System.Globalization;
using System.Text;

namespace Migration;

public record Customer(string Id, string Name, string Segment, int Patients, DateOnly Signed);

/// Invented legacy exports with the faults a real one has. `corrected` is the second extract the customer sends.
public static class SampleData
{
    public static readonly DateOnly Today = new(2026, 6, 1);

    public static readonly Customer[] Customers =
    [
        new("lakeside", "Lakeside Home Medical", "Enterprise", 1500, new(2026, 4, 6)),
        new("birchwood", "Birchwood Medical Supply", "Small business", 180, new(2026, 5, 4)),
    ];

    static readonly string[] Last = ["Rivera", "Okafor", "Lindqvist", "Haddad", "Nguyen", "Kowalski", "Mbeki", "Castillo", "O'Brien", "Sato"];
    static readonly string[] First = ["Ana", "Ben", "Carla", "Devon", "Elin", "Farid", "Grace", "Hollis", "Imani", "Jonas"];
    static readonly string[] Payers = ["Medicare Part B", "Medicaid", "Commercial PPO", "Self pay", "\"Blue Plan, Regional\""];
    static readonly string[] Hcpcs = ["E0601", "E1390", "K0001", "E0143", "A7030", "A4253", "E0260"];

    public static Dictionary<string, string> Export(Customer c, bool corrected)
    {
        var patients = new StringBuilder("patient_id,last_name,first_name,birth_date,payer\n");
        var orders = new StringBuilder("order_id,patient_id,hcpcs,ordered_on,status\n");
        var billing = new StringBuilder("line_id,order_id,billed,service_date\n");
        var order = 0;
        var line = 0;
        for (var p = 1; p <= c.Patients; p++)
        {
            var birth = new DateOnly(1935, 1, 1).AddDays(p * 7919 % 24000);
            var text = p % 3 == 0 ? birth.ToString("MM/dd/yyyy", CultureInfo.InvariantCulture) : birth.ToString("yyyy-MM-dd");
            if (!corrected && p % 61 == 0) text = "00/00/0000";
            patients.Append($"P-{10000 + p},{Last[p % Last.Length]},{First[p * 3 % First.Length]},{text},{Payers[p % Payers.Length]}\n");
            if (p == 17) patients.Append($"P-{10000 + p},{Last[p % Last.Length]},{First[p * 3 % First.Length]},{text},{Payers[p % Payers.Length]}\n");

            for (var k = 0; k < 1 + p % 3; k++)
            {
                order++;
                var day = new DateOnly(2024, 1, 1).AddDays(order * 37 % 800).ToString("yyyy-MM-dd");
                var status = order % 11 == 0 ? "open" : order % 17 == 0 ? "cancelled" : "delivered";
                if (!corrected && order % 97 == 0) status = "HOLD-7";
                var patient = !corrected && order % 131 == 0 ? "P-99999" : $"P-{10000 + p}";
                orders.Append($"O-{50000 + order},{patient},{Hcpcs[order % Hcpcs.Length]},{day},{status}\n");
                line++;
                var cents = 2500 + line * 1373 % 48000;
                var amount = (cents / 100m).ToString("0.00", CultureInfo.InvariantCulture);
                if (corrected && line % 50 == 0) amount = ((cents + 500) / 100m).ToString("0.00", CultureInfo.InvariantCulture);
                if (!corrected && line % 83 == 0) amount = "-" + amount;
                billing.Append($"B-{90000 + line},O-{50000 + order},{amount},{day}\n");
            }
        }
        return new() { ["patients"] = patients.ToString(), ["orders"] = orders.ToString(), ["billing"] = billing.ToString() };
    }
}
