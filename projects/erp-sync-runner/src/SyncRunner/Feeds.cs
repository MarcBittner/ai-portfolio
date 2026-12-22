namespace SyncRunner;

public record Row(string Id, string Code, string Tier, decimal Amount, int Version);

/// <summary>Stands in for the ERP APIs. All values are invented.</summary>
public static class Feeds
{
    public static IReadOnlyList<Row> For(string pipeline) => pipeline == "netsuite-prices" ? Prices : Stock;

    private static readonly Row[] Prices =
    [
        new("NS-1001", "POLO-NVY", "A", 35.50m, 2), new("NS-1002", "POLO-NVY", "B", 37.50m, 2),
        new("NS-1003", "POLO-NVY", "C", 39.50m, 2), new("NS-1004", "QZIP-GRY", "A", 54.00m, 2),
        new("NS-1005", "QZIP-GRY", "B", 57.00m, 2), new("NS-1006", "QZIP-GRY", "C", 31.00m, 2),
        new("NS-1007", "CAP-WHT", "A", 14.50m, 2), new("NS-1008", "CAP-WHT", "B", 0m, 2),
        new("NS-1009", "CAP-WHT", "C", 16.00m, 1),
    ];

    private static readonly Row[] Stock =
    [
        new("SAP-501", "POLO-NVY-M", "", 31, 2), new("SAP-502", "POLO-NVY-L", "", 64, 2),
        new("SAP-503", "QZIP-GRY-M", "", 25, 1), new("SAP-504", "QZIP-GREY-L", "", 48, 2),
        new("SAP-505", "CAP-WHT-OS", "", 180, 2),
    ];
}
