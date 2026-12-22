# court-cutover-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://court-cutover-desk-demo.tanglement.dev

![data conversion screen with the load blocked](docs/screenshot.png)

A court is replacing its old case management system. Before it goes live, someone has to show that every case and every dollar came across, that the new workflow sets legal dates correctly, and that the printed notices are right. This demo does those three checks for an invented municipal court. All names, cases and amounts are made up.

## Try it
1. Look under **1. Legacy data conversion**. The banner says the load is blocked by 4 discrepancies. Open **Query and sample rows** on any of them to see the SQL and the rows it found.
2. Under **3. Hearing notice**, the notice for case `M26-0017` is refused, because its old charge code has no statute yet.
3. Press **Add SPD-OLD to crosswalk**, **Merge identical copies**, **Hold for clerk** and **Hold payments**. The banner turns to *Ready to load*, the row and balance totals still add up, and the notice for `M26-0017` now prints.
4. Under **2. Workflow rule**, set **Days to arraignment, released** to `60` and press **Run test plan**. It shows *2 of 5 tests pass*, with the late dates marked.
5. Type `M26-0037` in **Case number** and press **Generate notice**. It is held, because there is no mailing address.

## Why it is built this way
- A fault blocks the load until someone decides what to do with it. Dates that cannot be known are held for the clerk, not guessed.
- Totals are shown as an equation (loaded, merged, held), so a lost row or cent is visible.
- The workflow rule is a Groovy script and the notice is a Velocity template, so they can be changed for one court without changing the application.
- The template runs in strict mode and a notice is refused when data is missing, so a blank line or a raw `$variable` never reaches a defendant.

## Technical details
- Java 21, Groovy 4, Apache Velocity 2.4, SQL on H2 in SQL Server compatibility mode (not a real SQL Server or Oracle). The HTTP server is the one built into the JDK.
- Each request rebuilds the database in memory from the same extract plus the fixes you chose, so visitors do not affect each other. Reloading the page starts over.
- Visitors can change the rule's two settings, not the script or the template.
- JUnit tests cover the planted faults, the row and balance totals, the rule's test plan, notice refusals and the HTTP server.
- Not included: sign-in, user permissions, screen configuration, reports, writing to a target system.

```sh
docker build -t court-cutover-desk . && docker run -p 8080:8080 court-cutover-desk
```
