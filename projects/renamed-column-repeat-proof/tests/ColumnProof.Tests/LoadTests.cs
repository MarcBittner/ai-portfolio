using ColumnProof;
using static ColumnProof.Tests.Make;

namespace ColumnProof.Tests;

public class LoadTests
{
    static readonly Dictionary<string, string> FromA = new() { ["day"] = "A" };

    [Fact]
    public void A_repeated_result_updates_its_row_and_a_second_load_adds_none()
    {
        var file = File(30, ("A", i => i + 1));
        var first = Loader.Load(Config, Records(20), file, FromA);
        Assert.Equal((10, 20, 30), (first.Added, first.Updated, first.Records.Rows.Count));
        var second = Loader.Load(Config, first.Records, file, FromA);
        Assert.Equal((0, 0, 30), (second.Added, second.Updated, second.Records.Rows.Count));
    }

    [Fact]
    public void One_unreadable_value_loads_nothing()
    {
        var file = File(30, ("A", i => i));
        file.Rows[29]["A"] = "soon";
        var records = Records(20);
        Assert.Throws<FormatException>(() => Loader.Load(Config, records, file, FromA));
        Assert.Equal(20, records.Rows.Count);
    }
}
