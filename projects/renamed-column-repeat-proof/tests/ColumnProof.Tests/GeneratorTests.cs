namespace ColumnProof.Tests;

public class GeneratorTests
{
    [Fact]
    public void The_committed_files_are_what_the_generator_writes_and_the_same_twice()
    {
        var one = Directory.CreateTempSubdirectory().FullName;
        var two = Directory.CreateTempSubdirectory().FullName;
        Generator.Maker.WriteAll(one);
        Generator.Maker.WriteAll(two);
        var files = Directory.GetFiles(one, "*", SearchOption.AllDirectories).Select(f => Path.GetRelativePath(one, f)).ToList();
        Assert.Equal(131, files.Count);
        foreach (var file in files)
        {
            Assert.Equal(File.ReadAllText(Path.Combine(one, file)), File.ReadAllText(Path.Combine(two, file)));
            Assert.Equal(File.ReadAllText(Path.Combine(one, file)), File.ReadAllText(Path.Combine(Repo.Data, file)));
        }
    }
}

static class Repo
{
    public static string Root
    {
        get
        {
            var dir = new DirectoryInfo(AppContext.BaseDirectory);
            while (!Directory.Exists(Path.Combine(dir.FullName, "tools"))) dir = dir.Parent!;
            return dir.FullName;
        }
    }
    public static string Data => Path.Combine(Root, "data");
}
