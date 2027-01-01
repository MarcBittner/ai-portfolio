namespace Router;

/// <summary>Made-up floors from a seed, for the test and the measurement. The sizes are catalog sizes.</summary>
public static class RandomFloors
{
    public static Floor Make(int seed, int widthInches = 480, int depthInches = 288, int runs = 12)
    {
        var random = new Random(seed);
        const int inch = Units.Inch, step = Units.Step;
        int width = widthInches * inch, depth = depthInches * inch, height = (24 + random.Next(0, 9)) * inch;
        int Grid(int lo, int hi) => random.Next(lo / 6, hi / 6 + 1) * step;

        var steel = new List<Obstacle>();
        var beams = Math.Max(1, widthInches / 160);
        for (var b = 0; b < beams; b++)
        {
            var x = Grid(widthInches * (b + 1) / (beams + 1) - 24, widthInches * (b + 1) / (beams + 1) + 24);
            var partial = random.Next(3) == 0;
            steel.Add(new Obstacle($"B-{b + 1}", SteelKind.Beam, x, x + 8 * inch, 0,
                partial ? depth * 3 / 4 : depth, random.Next(8, 17) * inch));
        }
        for (var c = 0; c < 2; c++)
        {
            var x = Grid(48, widthInches - 60);
            var y = Grid(36, depthInches - 48);
            steel.Add(new Obstacle($"K-{c + 1}", SteelKind.Column, x, x + 10 * inch, y, y + 10 * inch));
        }
        {
            var x = Grid(widthInches / 3, widthInches * 2 / 3);
            steel.Add(new Obstacle("Z-1", SteelKind.Zone, x, x + 36 * inch, 0, Grid(24, depthInches / 3)));
        }

        var list = new List<RunSpec>();
        var rows = depthInches / 24;
        var startRows = Enumerable.Range(0, rows).OrderBy(_ => random.Next()).ToArray();
        var endRows = Enumerable.Range(0, rows).OrderBy(_ => random.Next()).ToArray();
        for (var i = 0; i < runs; i++)
        {
            var a = new { X = Grid(12, 30), Y = (startRows[i % rows] * 24 + 12) * inch };
            var b = new { X = Grid(widthInches - 36, widthInches - 12), Y = (endRows[i % rows] * 24 + 12) * inch };
            switch (i % 3)
            {
                case 0:
                    var w = Catalog.DuctWidths[random.Next(Catalog.DuctWidths.Length - 2)];
                    var h = Catalog.DuctHeights[random.Next(Catalog.DuctHeights.Length - 1)];
                    list.Add(new RunSpec($"S-{i / 3 + 1}", RunKind.Duct, w * inch, h * inch,
                        new Conn(a.X, a.Y, 0), new Conn(b.X, b.Y, 0)));
                    break;
                case 1:
                    var d = Catalog.DrainSizes[random.Next(Catalog.DrainSizes.Length)];
                    var fall = d <= 2 ? 2 : 1;
                    var below = random.Next(0, 4);
                    var drop = (Math.Abs(a.X - b.X) + Math.Abs(a.Y - b.Y)) / step * fall / inch + 2;
                    list.Add(new RunSpec($"D-{i / 3 + 1}", RunKind.Drain, d * inch, d * inch,
                        new Conn(a.X, a.Y, below * inch), new Conn(b.X, b.Y, (below + drop) * inch), fall));
                    break;
                default:
                    var c = Catalog.ConduitSizes[random.Next(Catalog.ConduitSizes.Length)];
                    var under = random.Next(0, 5);
                    list.Add(new RunSpec($"C-{i / 3 + 1}", RunKind.Conduit, c * inch, c * inch,
                        new Conn(a.X, a.Y, under * inch), new Conn(b.X, b.Y, under * inch)));
                    break;
            }
        }
        return new Floor(width, depth, height, steel, list);
    }
}
