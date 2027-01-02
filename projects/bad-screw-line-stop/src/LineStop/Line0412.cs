namespace LineStop;

/// <summary>Unit 0412 and what the tool reads on it. Made up, and fixed so every visit is the same.</summary>
public static class Line0412
{
    public const string Unit = "0412";
    public static readonly Reading First = new(6.1m, 22);
    public static readonly Reading SameScrewAgain = new(10.1m, 25);
    public static readonly Reading NewScrew = new(10.2m, 61);
    public static readonly Reading Repair = new(10.0m, 58);
}
