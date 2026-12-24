using System.Buffers.Binary;
using System.Net;
using System.Net.Sockets;

namespace AccessDesk;

/// <summary>A block of IPv4 or IPv6 addresses. A single address is a block of one.</summary>
public readonly record struct Net(bool V6, UInt128 First, int Length)
{
    UInt128 All => V6 ? UInt128.MaxValue : uint.MaxValue;
    int Bits => V6 ? 128 : 32;
    public UInt128 Last => First | (All ^ Mask(Length));
    /// <summary>The block a lone reader most likely sits in: one local network.</summary>
    int Local => V6 ? 64 : 24;

    UInt128 Mask(int length) => length == 0 ? UInt128.Zero : All >> (Bits - length) << (Bits - length);
    Net Widen(int length) => new(V6, First & Mask(length), length);
    public double Size => Math.Pow(2, Bits - Length);
    public bool Contains(Net other) => V6 == other.V6 && other.Length >= Length && (other.First & Mask(Length)) == First;
    public bool Overlaps(Net other) => Contains(other) || other.Contains(this);

    public override string ToString() => $"{Text(V6, First)}/{Length}";

    static string Text(bool v6, UInt128 value)
    {
        var bytes = new byte[16];
        BinaryPrimitives.WriteUInt128BigEndian(bytes, value);
        return new IPAddress(v6 ? bytes : bytes[12..]).ToString();
    }

    static readonly Net[] NotPublic = [.. new[] { "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10", "127.0.0.0/8", "169.254.0.0/16", "0.0.0.0/8", "224.0.0.0/3", "fc00::/7", "fe80::/10", "ff00::/8", "::/127" }.Select(Parse)];

    public static Net Address(string text)
    {
        text = (text ?? "").Trim();
        // The framework also reads "198.18.64" and "010.1.1.1", each as a different address from the one the sender meant.
        var plainV4 = text.Split('.') is { Length: 4 } parts && parts.All(p => p.Length is > 0 and <= 3 && p.All(char.IsAsciiDigit) && (p == "0" || p[0] != '0'));
        if ((!plainV4 && !text.Contains(':')) || text.Contains('%') || text.Contains('[') || !IPAddress.TryParse(text, out var ip)) throw new Refused($"\"{Short(text)}\" is not an address.");
        if (ip.IsIPv4MappedToIPv6) ip = ip.MapToIPv4();
        var bytes = new byte[16];
        var raw = ip.GetAddressBytes();
        raw.CopyTo(bytes, 16 - raw.Length);
        var v6 = ip.AddressFamily == AddressFamily.InterNetworkV6;
        return new(v6, BinaryPrimitives.ReadUInt128BigEndian(bytes), v6 ? 128 : 32);
    }

    public static Net Parse(string text)
    {
        var slash = text.IndexOf('/');
        if (slash < 0) return Address(text);
        var address = Address(text[..slash]);
        if (!int.TryParse(text[(slash + 1)..], System.Globalization.NumberStyles.None, null, out var length) || length > address.Bits) throw new Refused($"\"{Short(text)}\" is not an address or a block.");
        var block = address.Widen(length);
        if (block.First != address.First) throw new Refused($"{Short(text)} starts in the middle of a block. Did you mean {block}?");
        return block;
    }

    /// <summary>Reads what a library may register: blocks, single addresses, "a - b" and "198.18.64.*", split by commas or lines.</summary>
    public static List<Net> ParseMany(string? text)
    {
        var parts = (text ?? "").Split(new[] { ',', ';', '\n', '\r' }, StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        if (parts.Length == 0) throw new Refused("An empty line is not an address.");
        var blocks = parts.SelectMany(One).ToList();
        foreach (var b in blocks)
        {
            if (NotPublic.Any(n => n.Contains(b))) throw new Refused($"{b} is a private address block. It exists inside every network, so the site never sees it. Ask the library for its public addresses.");
            if (b.Length < (b.V6 ? 32 : 16)) throw new Refused($"{b} is wider than one library can own. Ask for the blocks it really uses.");
        }
        return blocks;
    }

    static IEnumerable<Net> One(string part)
    {
        if (part.EndsWith(".*")) return [Parse(part[..^2] + ".0/24")];
        var dash = part.IndexOf('-');
        if (dash < 0) return [Parse(part)];
        var (from, to) = (Address(part[..dash]), Address(part[(dash + 1)..]));
        if (from.V6 != to.V6) throw new Refused($"{Short(part)} mixes two kinds of address.");
        if (from.First > to.First) throw new Refused($"{Short(part)} runs backwards.");
        var blocks = new List<Net>();
        for (var at = from; ;)
        {
            var length = at.Bits;
            while (length > 0 && at.Widen(length - 1) is var wider && wider.First == at.First && wider.Last <= to.First) length--;
            blocks.Add(at.Widen(length));
            var last = blocks[^1].Last;
            if (last >= to.First) return blocks;
            at = at with { First = last + 1 };
        }
    }

    /// <summary>The smallest single block around all the addresses, which must be of one family.</summary>
    public static Net Around(IReadOnlyList<Net> addresses)
    {
        var length = addresses.Min(a => a.Length);
        while (addresses.Any(a => a.Widen(length).First != addresses[0].Widen(length).First)) length--;
        return addresses[0].Widen(length);
    }

    /// <summary>
    /// The fewest and tightest blocks around our addresses that touch no foreign one. Contested holds addresses both sides use:
    /// no block can tell those readers apart. With <paramref name="within"/>, no block reaches outside of those.
    /// </summary>
    public static (List<Net> Blocks, List<Net> Contested) Cover(IReadOnlyList<Net> ours, IReadOnlyList<Net> foreign, IReadOnlyList<Net>? within = null)
    {
        bool Clean(Net block) => !foreign.Any(block.Overlaps) && (within == null || within.Any(w => w.Contains(block)));
        var blocks = new List<Net>();
        var contested = new List<Net>();
        void Split(List<Net> set)
        {
            if (set.Count == 0) return;
            var exact = Around(set);
            var local = exact.Length > exact.Local ? exact.Widen(exact.Local) : exact;
            if (Clean(local)) { blocks.Add(local); return; }
            if (Clean(exact)) { blocks.Add(exact); return; }
            if (exact.Length == exact.Bits) { contested.Add(exact); return; }
            var lower = set.ToLookup(a => a.Widen(exact.Length + 1).First == exact.First);
            Split([.. lower[true]]);
            Split([.. lower[false]]);
        }
        foreach (var family in ours.Distinct().GroupBy(a => a.V6).OrderBy(g => g.Key)) Split([.. family]);
        return (blocks, contested);
    }

    public static string Short(string text) => text.Length <= 60 ? text : text[..57] + "...";
}
