using System.Buffers.Binary;
using System.IO.Compression;

namespace Web;

/// <summary>An 8-bit gray picture, with only the steps the reader needs before Tesseract.</summary>
public sealed class Gray(int width, int height, byte[] pixels)
{
    public int Width => width;
    public int Height => height;
    public byte[] Pixels => pixels;

    // Reads the PNGs the drawing script writes (8-bit gray, not interlaced) and nothing else.
    public static Gray FromPng(byte[] file)
    {
        var at = 8;
        int w = 0, h = 0;
        using var data = new MemoryStream();
        while (at + 8 <= file.Length)
        {
            var length = BinaryPrimitives.ReadInt32BigEndian(file.AsSpan(at));
            var type = System.Text.Encoding.ASCII.GetString(file, at + 4, 4);
            var body = file.AsSpan(at + 8, length);
            if (type == "IHDR")
            {
                w = BinaryPrimitives.ReadInt32BigEndian(body);
                h = BinaryPrimitives.ReadInt32BigEndian(body[4..]);
                if (body[8] != 8 || body[9] != 0 || body[12] != 0) throw new InvalidDataException("not an 8-bit gray PNG");
            }
            else if (type == "IDAT") data.Write(body);
            at += length + 12;
        }
        data.Position = 0;
        var raw = new byte[(w + 1) * h];
        using (var zip = new ZLibStream(data, CompressionMode.Decompress)) zip.ReadExactly(raw);
        var px = new byte[w * h];
        for (var y = 0; y < h; y++)
        {
            var filter = raw[y * (w + 1)];
            for (var x = 0; x < w; x++)
            {
                int left = x > 0 ? px[y * w + x - 1] : 0, up = y > 0 ? px[(y - 1) * w + x] : 0;
                int corner = x > 0 && y > 0 ? px[(y - 1) * w + x - 1] : 0;
                var guess = filter switch
                {
                    1 => left,
                    2 => up,
                    3 => (left + up) / 2,
                    4 => Paeth(left, up, corner),
                    _ => 0,
                };
                px[y * w + x] = (byte)(raw[y * (w + 1) + 1 + x] + guess);
            }
        }
        return new Gray(w, h, px);
    }

    private static int Paeth(int a, int b, int c)
    {
        int p = a + b - c, pa = Math.Abs(p - a), pb = Math.Abs(p - b), pc = Math.Abs(p - c);
        return pa <= pb && pa <= pc ? a : pb <= pc ? b : c;
    }

    public void WritePgm(string path)
    {
        using var file = File.Create(path);
        file.Write(System.Text.Encoding.ASCII.GetBytes($"P5\n{width} {height}\n255\n"));
        file.Write(pixels);
    }

    private double At(double x, double y)
    {
        int x0 = (int)Math.Floor(x), y0 = (int)Math.Floor(y);
        double fx = x - x0, fy = y - y0;
        double P(int i, int j) => i < 0 || j < 0 || i >= width || j >= height ? 255 : pixels[j * width + i];
        return (P(x0, y0) * (1 - fx) + P(x0 + 1, y0) * fx) * (1 - fy) + (P(x0, y0 + 1) * (1 - fx) + P(x0 + 1, y0 + 1) * fx) * fy;
    }

    /// <summary>The picture turned by the slope of its lines, so that table lines run level.</summary>
    public (Gray Image, double Slope) Level()
    {
        double bestSlope = 0;
        long bestScore = -1;
        for (var step = -20; step <= 20; step++)
        {
            var slope = step * 0.001;
            var rows = new int[height];
            for (var y = 0; y < height; y++)
                for (var x = 0; x < width; x += 2)
                    if (pixels[y * width + x] < 128)
                    {
                        var row = (int)Math.Round(y - (x - width / 2.0) * slope);
                        if (row >= 0 && row < height) rows[row]++;
                    }
            var score = rows.Sum(r => (long)r * r);
            if (score > bestScore) (bestScore, bestSlope) = (score, slope);
        }
        var outPx = new byte[width * height];
        for (var y = 0; y < height; y++)
            for (var x = 0; x < width; x++)
                outPx[y * width + x] = (byte)At(x - (y - height / 2.0) * bestSlope, y + (x - width / 2.0) * bestSlope);
        return (new Gray(width, height, outPx), bestSlope);
    }

    public Gray Median()
    {
        var outPx = (byte[])pixels.Clone();
        var window = new byte[9];
        for (var y = 1; y < height - 1; y++)
            for (var x = 1; x < width - 1; x++)
            {
                var n = 0;
                for (var j = -1; j <= 1; j++)
                    for (var i = -1; i <= 1; i++) window[n++] = pixels[(y + j) * width + x + i];
                Array.Sort(window);
                outPx[y * width + x] = window[4];
            }
        return new Gray(width, height, outPx);
    }

    public Gray Enlarge(int times)
    {
        var outPx = new byte[width * times * height * times];
        for (var y = 0; y < height * times; y++)
            for (var x = 0; x < width * times; x++)
                outPx[y * width * times + x] = (byte)At((x + 0.5) / times - 0.5, (y + 0.5) / times - 0.5);
        return new Gray(width * times, height * times, outPx);
    }

    /// <summary>Black and white at Otsu's threshold.</summary>
    public Gray BlackAndWhite()
    {
        var count = new long[256];
        foreach (var p in pixels) count[p]++;
        double total = pixels.Length, sum = 0;
        for (var i = 0; i < 256; i++) sum += i * (double)count[i];
        double darkCount = 0, darkSum = 0, best = -1;
        var threshold = 128;
        for (var i = 0; i < 256; i++)
        {
            darkCount += count[i];
            darkSum += i * (double)count[i];
            if (darkCount == 0 || darkCount == total) continue;
            var gap = darkSum / darkCount - (sum - darkSum) / (total - darkCount);
            var between = darkCount * (total - darkCount) * gap * gap;
            if (between > best) (best, threshold) = (between, i);
        }
        return new Gray(width, height, pixels.Select(p => (byte)(p <= threshold ? 0 : 255)).ToArray());
    }

    /// <summary>Positions of the long table lines: rows (or columns) that are mostly dark.</summary>
    public List<int> Lines(bool horizontal, double share)
    {
        int outer = horizontal ? height : width, inner = horizontal ? width : height;
        var found = new List<int>();
        var start = -1;
        for (var a = 0; a <= outer; a++)
        {
            var dark = 0;
            if (a < outer)
                for (var b = 0; b < inner; b++)
                    if (pixels[horizontal ? a * width + b : b * width + a] < 128) dark++;
            if (dark > inner * share) { if (start < 0) start = a; }
            else if (start >= 0) { found.Add((start + a - 1) / 2); start = -1; }
        }
        return found;
    }

    public void Erase(IEnumerable<int> rows, IEnumerable<int> columns, int around)
    {
        foreach (var r in rows)
            for (var y = Math.Max(0, r - around); y <= Math.Min(height - 1, r + around); y++)
                Array.Fill(pixels, (byte)255, y * width, width);
        foreach (var c in columns)
            for (var x = Math.Max(0, c - around); x <= Math.Min(width - 1, c + around); x++)
                for (var y = 0; y < height; y++) pixels[y * width + x] = 255;
    }
}
