# officeholder-vote-loader

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://officeholder-vote-loader-demo.tanglement.dev

![checks holding a load before publication](docs/screenshot.png)

An advocacy team wants to publish how each state representative voted on climate bills. The bill feeds spell names differently, disagree on a vote and still list someone who has left office. The county files show a winner nobody has added yet. This page loads it all, holds what is wrong, and publishes only when every check passes. All people, bills and results are invented.

## Try it

1. Press **Reset sample data**, then **Load new feeds**. The banner reads **Not ready to publish: 5 of 5 checks fail**.
2. Under **Every vote belongs to a known officeholder**, press the first **Link name**. Both spellings of "A. C. Ruiz" now belong to Ana Cárdenas Ruiz.
3. Press **Drop this vote**, then **Use feed A: yes**, then **Add officeholder**. All five checks read **PASS**.
4. Press **Publish voting records**. A table shows each vote, followed by **What this table does not say**.
5. Press **Load new feeds** again. A new bill arrives with 7 new rows, the short name matches on its own, and the checks still pass.

## Why it is built this way

- Nothing is guessed. A name that does not match exactly, after accents, order, suffixes and common nicknames are removed, waits for a person. A wrong match would publish a vote under the wrong name.
- A person's answer is saved as data (a name link or a ruling), so it applies to later loads and the source rows stay as they arrived.
- Each check is one SQL query, shown on the page, so staff and engineers read the same rule.
- Loading is safe to repeat. A row that is already stored is skipped.

## Technical details

- Python 3.11 or later, FastAPI, SQLite through the standard library, one plain HTML page. API docs at `/docs`.
- `store.py` loads and matches, `schema.sql` holds the tables and the `votes` and `winners` views, `sample.py` holds the data.
- The two feeds are small nested JSON samples modelled on common bill-tracking services. Election results are summed from precinct rows.
- Tests (pytest, run in CI) cover name matching, each held problem, the publish block, reuse of a saved link and refused actions.
- Data resets on restart and visitors share it.
- Not included: live feed connections, scheduling, sign-in, a second chamber, cloud storage.

```sh
docker build -t officeholder-vote-loader . && docker run -p 8080:8080 officeholder-vote-loader
```
