using AccessDesk;

namespace AccessDesk.Tests;

public class NetTests
{
    static List<Net> A(params string[] a) => [.. a.Select(Net.Address)];

    [Theory]
    [InlineData("198.18.64.0/20", "198.18.79.255", true)]
    [InlineData("198.18.64.0/20", "198.18.80.0", false)]
    [InlineData("2001:db8:40::/48", "2001:db8:40:ffff::1", true)]
    [InlineData("2001:db8:40::/48", "2001:db8:41::1", false)]
    [InlineData("198.18.64.0/20", "2001:db8:40::1", false)]
    [InlineData("198.18.64.0/20", "::ffff:198.18.64.1", true)]
    public void Knows_what_a_block_holds(string block, string address, bool inside) => Assert.Equal(inside, Net.Parse(block).Contains(Net.Address(address)));

    [Theory]
    [InlineData("198.18.64.0 - 198.18.65.255", "198.18.64.0/23")]
    [InlineData("198.18.64.1-198.18.64.4", "198.18.64.1/32, 198.18.64.2/31, 198.18.64.4/32")]
    [InlineData("198.18.64.*", "198.18.64.0/24")]
    [InlineData("198.18.64.7", "198.18.64.7/32")]
    [InlineData("198.18.64.0/24, 198.18.66.0/24", "198.18.64.0/24, 198.18.66.0/24")]
    public void Reads_ranges_the_way_libraries_send_them(string sent, string blocks) => Assert.Equal(blocks, string.Join(", ", Net.ParseMany(sent)));

    [Theory]
    [InlineData("10.4.0.0/16", "private")]
    [InlineData("10.0.0.0/8", "private")]
    [InlineData("192.168.1.20", "private")]
    [InlineData("172.31.0.0/24", "private")]
    [InlineData("100.64.3.0/24", "private")]
    [InlineData("127.0.0.1", "private")]
    [InlineData("fd00::/48", "private")]
    [InlineData("198.18.64.9/20", "198.18.64.0/20")]
    [InlineData("8.0.0.0/7", "wider")]
    [InlineData("2001:d00::/24", "wider")]
    [InlineData("0.0.0.0-255.255.255.255", "wider")]
    [InlineData("198.18.64.9-198.18.64.2", "backwards")]
    [InlineData("198.18.64.300", "not an address")]
    [InlineData("198.18.64", "not an address")]
    [InlineData("hello", "not an address")]
    [InlineData("", "not an address")]
    [InlineData("198.18.64.0/33", "not an address")]
    public void Refuses_what_can_only_be_a_mistake(string sent, string says) =>
        Assert.Contains(says, Assert.Throws<Refused>(() => Net.ParseMany(sent)).Message);

    // 64 = 0100 0000 and 75 = 0100 1011 share four bits of the third byte, so /20. 100 and 101 share seven, so /23.
    [Fact]
    public void The_tight_cover_steps_around_other_peoples_addresses()
    {
        var ours = A("198.18.64.17", "198.18.66.140", "198.18.70.9", "198.18.75.33", "198.18.100.12", "198.18.101.40");
        Assert.Equal("198.18.64.0/18", Net.Around(ours).ToString());
        var (blocks, contested) = Net.Cover(ours, [.. A("198.18.90.5", "198.18.97.61"), Net.Parse("198.18.112.0/22")]);
        Assert.Equal("198.18.64.0/20, 198.18.100.0/23", string.Join(", ", blocks));
        Assert.Empty(contested);
    }

    [Fact]
    public void A_lone_address_gets_its_24_unless_a_stranger_shares_it()
    {
        Assert.Equal("198.18.5.0/24", string.Join(", ", Net.Cover(A("198.18.5.9"), []).Blocks));
        Assert.Equal("198.18.5.9/32", string.Join(", ", Net.Cover(A("198.18.5.9"), A("198.18.5.200")).Blocks));
        Assert.Equal("2001:db8:40:1::/64", string.Join(", ", Net.Cover(A("2001:db8:40:1::7"), []).Blocks));
    }

    [Fact]
    public void An_address_used_by_both_sides_is_reported_not_given_away()
    {
        var (blocks, contested) = Net.Cover(A("198.18.5.9", "198.18.6.1"), A("198.18.5.9"));
        Assert.Equal("198.18.6.0/24", string.Join(", ", blocks));
        Assert.Equal("198.18.5.9/32", string.Join(", ", contested));
    }

    [Fact]
    public void Both_address_families_are_covered_apart() =>
        Assert.Equal("198.18.5.0/24, 2001:db8:40:1::/64", string.Join(", ", Net.Cover(A("2001:db8:40:1::7", "198.18.5.9"), []).Blocks));
}
