using System.Reflection;
using System.Text.RegularExpressions;
using Xunit;

public class TraceabilityTests
{
    [Fact]
    public void EveryRequirementInTheDesignHasATestAndEveryTestNamesARealOne()
    {
        var dir = new DirectoryInfo(AppContext.BaseDirectory);
        while (dir is not null && !File.Exists(Path.Combine(dir.FullName, "docs", "design.md"))) dir = dir.Parent;
        var design = File.ReadAllText(Path.Combine(dir!.FullName, "docs", "design.md"));
        var specified = Regex.Matches(design, @"^\| (REQ-\d\d) ", RegexOptions.Multiline).Select(m => m.Groups[1].Value).ToHashSet();
        var tested = typeof(TraceabilityTests).Assembly.GetTypes().SelectMany(t => t.GetMethods())
            .SelectMany(m => m.GetCustomAttributesData())
            .Where(a => a.AttributeType == typeof(TraitAttribute) && (string)a.ConstructorArguments[0].Value! == "req")
            .Select(a => (string)a.ConstructorArguments[1].Value!).ToHashSet();
        Assert.NotEmpty(specified);
        Assert.Equal(specified.Order(), tested.Order());
    }
}
