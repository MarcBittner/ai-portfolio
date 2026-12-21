import { BandChart } from "./components/BandChart";
import { SegmentBars } from "./components/SegmentBars";
import { Sparkline } from "./components/Sparkline";
import { StatusBadge } from "./components/StatusBadge";

const demo = [10, 11, 10, 12, 11, 10, 13, 11, 10, 24, 11, 10];

export function Gallery() {
  return (
    <main>
      <section className="intro">
        <h2>Components</h2>
        <p>
          The pieces the monitor screens are built from, shown on fixed sample data. A designer's sketch becomes one
          component with a few props; every screen reuses it. Colours and spacing come from the CSS variables at the top
          of the stylesheet.
        </p>
      </section>
      <section className="card">
        <h3>StatusBadge</h3>
        <p className="row-inline">
          <StatusBadge tone="ok">healthy</StatusBadge>
          <StatusBadge tone="alert">2 to review</StatusBadge>
          <StatusBadge tone="muted">expected</StatusBadge>
        </p>
      </section>
      <section className="card">
        <h3>Sparkline</h3>
        <p className="row-inline">
          <Sparkline values={demo} />
          <Sparkline values={demo} tone="alert" />
        </p>
      </section>
      <section className="card">
        <h3>BandChart</h3>
        <BandChart
          values={demo}
          lower={demo.map(() => 8)}
          upper={demo.map(() => 14)}
          anomalies={[{ id: "s", table: "t", metric: "m", date: "sample", day: 9, value: 24, expected: 11, z: 9, direction: "high", verdict: null }]}
          height={120}
          label="Sample band chart"
        />
      </section>
      <section className="card">
        <h3>SegmentBars</h3>
        <SegmentBars
          rows={[
            { segment: "EU", value: 1, expected: 2, delta: -1, share: 0.8 },
            { segment: "NA", value: 1, expected: 1, delta: 0, share: 0.15 },
            { segment: "APAC", value: 1, expected: 1, delta: 0, share: 0.05 },
          ]}
        />
      </section>
    </main>
  );
}
