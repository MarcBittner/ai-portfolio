/** Under the picture: what each shape shows, in words, what to hold against it, and every county. */
import { useMemo, useState } from "react";
import { type County, type Model, YEARS } from "./atlas";
import { n, when } from "./text";

export const share = (part: number, whole: number) => ((100 * part) / whole).toFixed(1);

const COLUMNS: { label: string; value: (c: County) => string | number; number?: boolean }[] = [
  { label: "County", value: (c) => c.name },
  { label: "State", value: (c) => c.state },
  { label: "Largest in", value: (c) => c.top, number: true },
  { label: "Largest count", value: (c) => c.most, number: true },
  { label: "In 2020", value: (c) => c.now, number: true },
  { label: "Borders since", value: (c) => c.since ?? 9999, number: true },
];

function Table({ model, onChoose }: { model: Model; onChoose: (i: number) => void }) {
  const [sort, setSort] = useState({ column: 0, up: true });
  const [filter, setFilter] = useState("");
  const [shown, setShown] = useState(25);
  const rows = useMemo(() => {
    const words = filter.toLowerCase().split(/[\s,]+/).filter(Boolean);
    const { value } = COLUMNS[sort.column];
    return model.counties
      .filter((c) => words.every((w) => `${c.name} ${c.state}`.toLowerCase().includes(w)))
      .sort((a, b) => {
        const x = value(a), y = value(b);
        const order = typeof x === "number" ? x - (y as number) : x.localeCompare(y as string, "en");
        return (sort.up ? order : -order) || a.fips.localeCompare(b.fips);
      });
  }, [model, sort, filter]);
  const cell = (c: County, k: number) => {
    if (k === 0) return <button className="link" onClick={() => onChoose(c.i)}>{c.name}</button>;
    if (k === 1) return c.state;
    if (k === 2) return when(c.top);
    if (k === 5) return c.since ?? "not read";
    return n(k === 3 ? c.most : c.now);
  };
  return (
    <section aria-labelledby="every">
      <h2 id="every">Every county</h2>
      <label className="filter">Filter by county or state
        <input type="text" value={filter} maxLength={60}
               onChange={(e) => { setFilter(e.target.value); setShown(25); }} />
      </label>
      <p role="status" className="small">{n(rows.length)} counties. Press a county name to find it in the picture.</p>
      <div className="scroll" tabIndex={0} role="region" aria-label="Table of counties">
        <table>
          <thead>
            <tr>
              {COLUMNS.map((column, k) => (
                <th key={column.label} className={column.number ? "num" : ""}
                    aria-sort={sort.column === k ? (sort.up ? "ascending" : "descending") : "none"}>
                  <button onClick={() => setSort({ column: k, up: sort.column === k ? !sort.up : !column.number })}>
                    {column.label}{sort.column === k ? (sort.up ? " ↑" : " ↓") : ""}
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.slice(0, shown).map((c) => (
              <tr key={c.fips}>
                {COLUMNS.map((column, k) => <td key={column.label} className={column.number ? "num" : ""}>{cell(c, k)}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {shown < rows.length && <button className="plain" onClick={() => setShown(shown + 100)}>Show 100 more</button>}
    </section>
  );
}

const SOURCE_NAMES: Record<string, string> = {
  "cencounts.csv": "1900 to 1990 counts: the Census Bureau’s table by Richard Forstall, as CSV",
  "co-est2009-alldata.csv": "2000 counts: Census Bureau county file",
  "co-est00int-tot.csv": "2010 counts: Census Bureau county file",
  "CenPop2020_Mean_CO.txt": "2020 counts: Census Bureau county file",
  "book-1790-1990.pdf": "Border dates: Part IV of “Population of States and Counties of the United States: 1790 to 1990”",
  "us-atlas-3.0.1.tgz": "County shapes: us-atlas 3",
  "cb_2020_us_county_5m.zip": "Names and later shapes: Census Bureau 2020 county boundaries",
};
const CHECK = "https://www.census.gov/library/stories/2021/08/more-than-half-of-united-states-counties-were-smaller-in-2020-than-in-2010.html";

export function Below({ model, onChoose }: { model: Model; onChoose: (i: number) => void }) {
  const f = model.atlas.facts;
  const early = f.byCensus.slice(0, YEARS.indexOf(1950) + 1).reduce((a, b) => a + b, 0);
  const plains = model.counties.filter((c) => ["North Dakota", "South Dakota", "Nebraska", "Kansas"].includes(c.state));
  const plainsEarly = plains.filter((c) => c.top <= 1950).length;
  return (
    <div className="below">
      <section aria-labelledby="words">
        <h2 id="words">The three pictures in words</h2>
        <h3>The map</h3>
        <p>Each of {n(f.counties)} counties is colored by the census of its largest count. A band of early peaks runs
          down the Great Plains: in North Dakota, South Dakota, Nebraska and Kansas, {n(plainsEarly)} of{" "}
          {n(plains.length)} counties were largest in 1950 or before.</p>
        <h3>The piles</h3>
        <p>Each county is one dot over its census. The 2020 pile holds {n(f.byCensus[12])} dots, the largest of the
          13. The other {n(f.past)} counties are in earlier piles, {n(early)} of them in 1950 or before. The smallest
          pile is 1990, with {n(f.byCensus[9])}.</p>
        <h3>The people</h3>
        <p>With each dot’s area set to its people in 2020, the earlier piles turn thin. The counties at their largest
          hold {share(f.peopleAtLargest, f.people)} in 100 people. Those largest in 1950 or before hold{" "}
          {share(f.peoplePeakedBy1950, f.people)} in 100.</p>
      </section>
      <section aria-labelledby="hold">
        <h2 id="hold">What to hold against it</h2>
        <p><strong>Borders moved.</strong> A county that was cut in two can look as if its people had left. The
          Census Bureau’s book says since when each county’s borders have changed little; the date was read
          for {n(f.dated)} of {n(f.counties)}. For {n(f.peakBeforeBorderChange)} of them the largest count came before
          such a change, and an open ring marks them when chosen. Counting only censuses within today’s borders,{" "}
          {n(f.pastWithinBorders)} of {n(f.dated)} are still past their largest
          ({Math.round((100 * f.pastWithinBorders) / f.dated)} in 100). With every count it is {n(f.past)} of{" "}
          {n(f.counties)} ({Math.round((100 * f.past) / f.counties)} in 100). The finding stands.</p>
        <p><strong>A check from outside.</strong> Here {n(f.grew2010s)} counties grew from 2010 to 2020,{" "}
          {Math.round((100 * f.grew2010s) / f.counties)} in 100. The{" "}
          <a href={CHECK}>Census Bureau wrote</a> that 47 percent did.</p>
        <p><strong>Small print.</strong> A county with no early counts starts at its first one, and 1900 stands for
          1900 or before. A largest count reached twice takes the later census. The Valdez-Cordova area of Alaska was
          split before 2020; its two parts, Chugach and Copper River, start in 2020. Puerto Rico is not in these
          files. The counts do not say why people moved.</p>
      </section>
      <Table model={model} onChoose={onChoose} />
      <footer>
        <h2>Where it comes from</h2>
        <p>US Census counts, 1900 to 2020.</p>
        <ul>
          {model.atlas.sources.map((s) => (
            <li key={s.file}><a href={s.url}>{SOURCE_NAMES[s.file]}</a>, fetched {s.fetched}</li>
          ))}
        </ul>
      </footer>
    </div>
  );
}
