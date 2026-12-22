# campus-data-integration-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://campus-data-integration-desk-demo.tanglement.dev

![integration desk screen](docs/screenshot.png)

A team that connects colleges' student record systems to a student success platform has to know which campuses will go live on time, what is blocking the others, and who has room to help. This desk loads each campus's files, rejects bad rows with a reason, checks that the totals add up and only then allows go-live. The campuses, people and data are invented.

## Try it

1. Press **Reset sample data**. **Harbor Community College** is blocked, and **Marcus T.** shows more hours due than he has.
2. Press **Harbor Community College**, then choose **Lena O.** under **Engineer**. The overload warning goes away.
3. Press **Northfield State University**, then **Run load**. Two checks fail: **gpa** is not mapped, and half the enrollment rows are rejected.
4. Under **Field mapping** set **gpa** to **CUM_GPA_4PT**. Under **Term codes** set **202680** to **2026FA**. Press **Run load** again. Every check passes, and the few rows that are really wrong stay rejected.
5. Press **Approve go-live**, then **Status note** for a short update you could send to the campus.

## Why it is built this way

- Every source row is either published or rejected with one reason, so the totals can be checked against the registrar's count and credit hours.
- Publishing is one database function in one transaction. Running a load again replaces the campus's rows and cannot double them.
- Go-live is refused by the server until every check passes on a current load. Changing a mapping throws the old result away.
- A few bad rows do not stop a campus: up to 2% rejects pass, and the rejected rows download as a file for the campus to fix at source.

## Technical details

- Python 3.11, FastAPI (`/docs`), pandas for mapping and row validation, PostgreSQL 15 through psycopg.
- A PL/pgSQL function (`src/campusdesk/schema.sql`) publishes staged rows and returns the reconciliation.
- One plain HTML page, no build step. One Docker image with its own PostgreSQL, or set `DATABASE_URL`. Data resets on restart, and visitors share it.
- Tests: pytest for the validation rules, and for the API against a real PostgreSQL, run in CI.
- Not included: sign-in, live connections to student systems, scheduled loads, history of earlier runs.

```sh
docker build -t campus-data-integration-desk . && docker run -p 8080:8080 campus-data-integration-desk
```
