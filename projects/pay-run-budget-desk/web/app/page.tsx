import Desk from "./Desk";

export default function Page() {
  return (
    <main>
      <h1>Will it still work for the largest client?</h1>
      <p>
        Three clients share one payroll database: 200, 4,000 and 40,000 employees. Pick a task, choose fixes, and measure it. A release is blocked
        when any client is over the budget or gets a different answer.
      </p>
      <Desk />
      <footer>
        All data is made up. A .NET 8 Web API runs real SQL on SQLite, standing in for SQL Server. &quot;Work&quot; is SQLite&apos;s count of the steps it
        ran, so it does not depend on how fast this server is. Each combination is measured once; the time shown is from that run. Here a query never
        crosses a network; in production each one also costs a round trip.
      </footer>
    </main>
  );
}
