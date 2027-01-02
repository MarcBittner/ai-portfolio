using ColumnProof;

namespace ColumnProof.Tests;

public class CountTests
{
    [Fact]
    public void The_checker_decides_all_120_without_the_truth_file()
    {
        var copy = Directory.CreateTempSubdirectory().FullName;
        foreach (var dir in new[] { "config", "count" })
        {
            Directory.CreateDirectory(Path.Combine(copy, dir));
            foreach (var file in Directory.GetFiles(Path.Combine(Repo.Data, dir)).Where(f => Path.GetFileName(f) != "truth.json"))
                File.Copy(file, Path.Combine(copy, dir, Path.GetFileName(file)));
        }
        Assert.Equal(120, Count.Decide(copy).Count);
        foreach (var source in new[] { "Comparison.cs", "Table.cs", "PartnerConfig.cs", "Loader.cs", "Checks.cs" })
            Assert.DoesNotContain("truth", File.ReadAllText(Path.Combine(Repo.Root, "src", "ColumnProof", source)), StringComparison.OrdinalIgnoreCase);
    }

    [Fact]
    public void The_120_give_the_same_result_twice_and_each_way_is_scored_on_all_of_them()
    {
        var one = Count.Run(Repo.Data);
        var two = Count.Run(Repo.Data);
        Assert.Equal(System.Text.Json.JsonSerializer.Serialize(one), System.Text.Json.JsonSerializer.Serialize(two));
        Assert.Equal(3, one.Ways.Count);
        Assert.All(one.Ways, w => Assert.Equal(120, w.LoadedRight + w.HeldRight + w.Wrong + w.Stopped));
        Assert.Equal(10, one.Kinds.Count);
        Assert.All(one.Kinds, k => Assert.Equal(12, k.Files));
    }

    [Fact]
    public void No_partner_is_named_in_the_program()
    {
        var src = Path.Combine(Repo.Root, "src", "ColumnProof");
        var files = Directory.GetFiles(src, "*.cs").Concat(Directory.GetFiles(Path.Combine(src, "wwwroot"))).ToList();
        Assert.True(files.Count > 5);
        foreach (var file in files)
            Assert.DoesNotMatch(@"(?i)\b(lab|insurer|scheduling)\b", File.ReadAllText(file));
    }
}
