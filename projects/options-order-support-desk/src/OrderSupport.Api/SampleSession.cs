namespace OrderSupport.Api;

/// <summary>An invented morning with three faults in it.</summary>
public static class SampleSession
{
    public const int Now = 9_000;

    public static readonly Session Value = new(
        [
            new("ACME 105 Call", "ACME", true, 105, 45 / 365.0, 0.32, 100),
            new("ACME 95 Put", "ACME", false, 95, 45 / 365.0, 0.36, 100),
            new("BOLT 50 Call", "BOLT", true, 50, 30 / 365.0, 0.45, 100),
        ],
        [
            new(0, "ACME", 102.00), new(0, "BOLT", 48.00),
            new(1_000, "BOLT", 48.00), new(1_900, "ACME", 102.10),
            new(2_900, "ACME", 102.05), new(3_900, "ACME", 101.90),
            new(5_600, "BOLT", 52.00),
            new(Now - 100, "ACME", 101.95), new(Now - 100, "BOLT", 52.10),
        ],
        [
            new(100, "O-1001", "algo: quoter", "ACME 105 Call", Side.Buy, 40, null),
            new(2_000, "O-1002", "trader: desk 1", "ACME 95 Put", Side.Buy, 70, 1.90),
            new(3_000, "O-1003", "algo: hedger", "ACME 95 Put", Side.Buy, 60, null),
            new(5_200, "O-1004", "algo: quoter", "BOLT 50 Call", Side.Sell, 30, null),
        ],
        [
            new(180, "O-1001", "E-7001", 40),
            new(900, "O-1001", "E-7001", 40, "resent after gateway reconnect"),
            new(4_000, "O-1002", "E-7002", 70),
            new(4_100, "O-1003", "E-7003", 60),
            new(5_300, "O-1004", "E-7004", 30),
        ]);
}
