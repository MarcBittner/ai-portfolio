namespace BranchMerge;

public static class Sample
{
    static readonly string[] Names = ["bridge-supply", "high-dose-labs", "yearly-visit"];

    public const string Fault = "r.DaysLeft < 7 && LabIsDue(r)";

    public static readonly CheckRequest Request = new(Read("base"),
        [.. Names.Select(n => new Branch(n, Read(n + ".ticket").Trim(), Read(n + ".code"), Read(n + ".tests")))]);

    public static readonly string[] Repairs = Read("repairs").Trim().Split('\n');

    public static bool IsUnchanged(CheckRequest q) =>
        q.Merged is null && q.Base == Request.Base && q.Branches.SequenceEqual(Request.Branches);

    static string Read(string name)
    {
        using Stream s = typeof(Sample).Assembly.GetManifestResourceStream($"BranchMerge.Api.Sample.{name}.txt")!;
        return new StreamReader(s).ReadToEnd().Replace("\r\n", "\n");
    }
}
