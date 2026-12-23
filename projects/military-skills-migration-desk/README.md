# military-skills-migration-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://military-skills-migration-desk-demo.tanglement.dev

![regression run listing service records where the .NET code differs from the Java code](docs/screenshot.png)

An application that turns military training into civilian credentials is being moved from Java to .NET and Angular. A service member must get the same answer before and after. This demo runs the old Java rules and the new .NET rules over the same 40 records, lists every record that differs and says which porting mistake caused it. All people, hour requirements and records are invented.

## Try it

1. Read the headline on **1 Regression run**. It says how many of the 40 records differ from the Java application.
2. Tick **Count the boundary day**, **Truncate credit hours per course** and **Ignore case in occupation codes**, in that order. The count stays at 39 after the first, drops to 3 after the second, and reads **All 40 records match the Java application** after the third.
3. Press **Reset to first port**, then press a record number such as **SM-104** in the table. The old Java page and the new Angular view of that person appear side by side.
4. Press **3 Components** to see what moved, what it depends on and how each part is checked.
5. Press **4 SQL tuning** to see the report query before and after, with the logical reads of each.

## Why it is built this way

- The Java code runs next to the .NET code, so the comparison is with the real old behaviour and not with a written description of it.
- The three seeded mistakes are ones a port really makes: a changed boundary test, rounding a total instead of truncating each row, and a lost case-insensitive match.
- Each difference names its cause by switching on one fix at a time and seeing which one changes the answer.
- The query rewrite is tested on SQL Server for equal rows as well as fewer reads, because a faster query with different rows is a bug.

## Technical details

- Java 21 (the old rules and its server-rendered page, no framework), C# on ASP.NET Core 8, Angular 20.
- One container: the .NET app starts the Java program and calls it over the loopback address.
- T-SQL in [`src/Migration.Api/sql`](src/Migration.Api/sql): tables, both queries, two indexes and the seed of 20,000 members and 800,000 courses.
- Tests: Java rule checks, xUnit tests of the port, a comparison of every record against the running Java program, and the two queries on SQL Server 2022 (2,441 logical reads before, 607 after).
- Not included: a real JSP container, Azure SQL, sign-in and saved changes. The live page shows the SQL and the recorded figures; it does not run SQL Server.

```sh
docker build -t military-skills-migration-desk . && docker run -p 8080:8080 military-skills-migration-desk
```
