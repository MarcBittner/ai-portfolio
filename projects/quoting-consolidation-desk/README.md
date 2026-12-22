# quoting-consolidation-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://quoting-consolidation-desk-demo.tanglement.dev

![quoting consolidation screen](docs/screenshot.png)

A manufacturer that runs three old quoting systems wants one platform, but each old system holds pricing rules and shop floor data that nobody wrote down. This demo prices past quotes again on the new platform and says which old system can be switched off, which to redirect and which to keep. The systems, rules and quotes are invented.

## Try it

1. Read the totals at the top: **59 of 72** past quotes would change and **0 of 3** systems are safe to retire.
2. Under **Machining quoter**, press **Move "Drawing revision to the shop"**, then **Move "Export control flag to the shop"**. Export-controlled jobs unmarked drops from 3 to 0.
3. Press **Move "Titanium tool wear"**. The price difference falls to 18,504 and the machining system changes to **REDIRECT**.
4. Press **Move "Tight tolerance inspection"**, then **Move "Small lot set-up"**. It changes to **RETIRE** and the totals show **1 of 3**.
5. Press **Inspect Sheet metal quoter** to see its rules, the quotes that would change and a decision note. **Start again** resets the page.

## Why it is built this way

- A system is judged by replaying its past quotes, not by a feature list, so a rule that nobody wrote down still shows up as a price or data difference.
- Price is not enough. A job can cost the same and still reach the factory without its drawing revision, export control flag or material certificate.
- **RETIRE** needs no differences at all. **REDIRECT** allows at most 2% price difference and no lost data.
- Each card puts the team's estimate next to the days the rules add up to, so an estimate can be challenged.

## Technical details

- Python 3.11 and FastAPI, with a plain HTML, CSS and JavaScript page. One endpoint, `POST /api/replay`, takes the rules already moved and returns verdicts, differences and notes.
- The page holds the moved rules, so the server keeps no state and visitors do not affect each other.
- Tests: pytest on the verdicts and the API.
- Not included: sign-in, a database, real CAD or ERP connections, and the access controls that export-controlled data would need.

```sh
docker build -t quoting-consolidation-desk . && docker run -p 8080:8080 quoting-consolidation-desk
```
