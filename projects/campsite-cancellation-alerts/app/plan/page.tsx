const TASKS = [
  ['Matching rules: whole stay open, first in line, site held', 'shared/domain.ts', 'Web and app', 'Unit tests'],
  ['Alerts screen: list, message, offline queue', 'shared/AlertsScreen.tsx', 'iOS, Android, web preview', 'Bundles for both phone platforms in CI'],
  ['Search with availability, server rendered', 'app/page.tsx', 'Web', 'Production build'],
  ['Campground pages, static for search engines', 'app/campgrounds/[slug]/page.tsx', 'Web', 'Production build'],
  ['Sync that is safe to send twice', 'app/api/sync/route.ts', 'Server', 'Unit tests'],
];

const RELEASE = [
  ['iOS', 'TestFlight build, permission text for notifications, check signing certificate and provisioning profile dates, App Store review'],
  ['Android', 'Internal testing track, notification permission on Android 13 and later, staged rollout'],
  ['Web', 'Preview deploy, page speed check on the campground pages, then production'],
];

export default function Plan() {
  return (
    <>
      <h1>Build plan for this feature</h1>
      <p>How one spec, &ldquo;tell me when a sold-out campground opens&rdquo;, splits across the two front ends.</p>
      <div className="table">
        <table>
          <thead>
            <tr>
              <th>Task</th>
              <th>Code</th>
              <th>Runs on</th>
              <th>Checked by</th>
            </tr>
          </thead>
          <tbody>
            {TASKS.map((row) => (
              <tr key={row[1]}>
                {row.map((cell) => (
                  <td key={cell}>{cell}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <h2 style={{ marginTop: 20 }}>Release steps still to do</h2>
      <p>This demo has not been submitted to either app store, and it sends no real push messages.</p>
      <div className="table">
        <table>
          <thead>
            <tr>
              <th>Platform</th>
              <th>Steps</th>
            </tr>
          </thead>
          <tbody>
            {RELEASE.map(([p, steps]) => (
              <tr key={p}>
                <td>{p}</td>
                <td>{steps}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
