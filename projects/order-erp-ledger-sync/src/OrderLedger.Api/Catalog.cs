namespace OrderLedger.Api;

public static class Catalog
{
    public static readonly IReadOnlyList<Product> Seed =
    [
        new("TRAIL-BOOT-42", "Trail boot, size 42", 12900, 40),
        new("SHELL-JKT-M", "Shell jacket, M", 18900, 25),
        new("MERINO-TEE-L", "Merino tee, L", 6500, 60),
        new("HEADLAMP-350", "Headlamp 350 lm", 3495, 8),
        new("WATER-BTL-1L", "Water bottle 1 L", 1850, 200),
    ];
}
