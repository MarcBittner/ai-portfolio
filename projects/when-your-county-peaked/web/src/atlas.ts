/** The one data file, read into counties the page can ask about. */
export const YEARS = [1900, 1910, 1920, 1930, 1940, 1950, 1960, 1970, 1980, 1990, 2000, 2010, 2020];

export type Layout = {
  W: number; H: number; base: number; columns: number[]; radius: number; k: number;
  pile: number[]; people: number[];
};

export type Facts = {
  counties: number; byCensus: number[]; past: number; peakedBy1950: number; people: number;
  peopleByCensus: number[]; peopleAtLargest: number; peoplePeakedBy1950: number; grew2010s: number;
  dated: number; peakBeforeBorderChange: number; pastWithinBorders: number;
};

export type Atlas = {
  facts: Facts;
  sources: { file: string; url: string; fetched: string; sha256: string }[];
  states: string[];
  counties: [string, string, number, (number | null)[], number | null][];
  rings: number[][][];
  borders: number[][];
  layout: { wide: Layout; narrow: Layout };
};

export type County = {
  i: number; fips: string; name: string; state: string; counts: (number | null)[];
  since: number | null; top: number; most: number; now: number; shade: number;
  /** Outer rings in the map's own units, largest first. */
  rings: Float64Array[];
};

export type Model = {
  atlas: Atlas; counties: County[]; states: string[]; index: Map<string, number>;
  borders: Float64Array[];
  /** 1-based place by people in 2020. */
  rank: number[];
  byState: number[][];
};

/** The largest count; a tie takes the later census. */
export function peak(counts: (number | null)[]): number {
  let top = 0;
  counts.forEach((n, k) => { if (n !== null && n >= (counts[top] ?? 0)) top = k; });
  return YEARS[top];
}

/** One hue for time: darkest is longest ago, gray is 2020. */
export const SHADES = ["#0B3B45", "#1D6470", "#4B8E99", "#86B4BB", "#DAD9D3"];
export const shadeOf = (year: number) => (year <= 1910 ? 0 : year <= 1950 ? 1 : year <= 1990 ? 2 : year <= 2010 ? 3 : 4);

/** Rings are stored in quarter units, each point as its step from the one before. */
function unpack(flat: number[]): Float64Array {
  const out = new Float64Array(flat.length);
  let x = 0, y = 0;
  for (let i = 0; i < flat.length; i += 2) {
    x += flat[i]; y += flat[i + 1];
    out[i] = x / 4; out[i + 1] = y / 4;
  }
  return out;
}

export function decode(atlas: Atlas): Model {
  const counties: County[] = atlas.counties.map(([fips, name, state, counts, since], i) => {
    const top = peak(counts);
    return {
      i, fips, name, state: atlas.states[state], counts, since, top, most: counts[YEARS.indexOf(top)]!,
      now: counts[12]!, shade: shadeOf(top), rings: atlas.rings[i].map(unpack),
    };
  });
  const rank: number[] = [];
  [...counties].sort((a, b) => b.now - a.now).forEach((c, k) => { rank[c.i] = k + 1; });
  const byState = atlas.states.map((s) =>
    counties.filter((c) => c.state === s).sort((a, b) => a.name.localeCompare(b.name, "en")).map((c) => c.i));
  return {
    atlas, counties, states: atlas.states, rank, byState,
    index: new Map(counties.map((c) => [c.fips, c.i])), borders: atlas.borders.map(unpack),
  };
}
