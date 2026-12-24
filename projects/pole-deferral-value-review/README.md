# pole-deferral-value-review

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://pole-deferral-value-review-demo.tanglement.dev

![main screen](docs/screenshot.png)

An electric utility planned to replace about a thousand poles because they are old. An engineering model says most of them are fine, but the old work orders still go out, and nobody can say which savings are real. This demo checks each planned pole against the public strength rule, says replace, keep or measure first, and then follows the pole to its work order and into the closed books. The result is a value review that a finance team can take apart. The utility and all its data are invented.

## Try it

1. Press **Start the quarterly review**, then **Open Not matched**. Each row says why an order has no pole. In the row with number `P-00734`, press **Use 0733**. The bars **Replacement order really stopped** and **Booked** rise by one pole.
2. Open **Measure first**. The top card is pole 1187: 30.2 inches or more means keep. Type `30.5` and press **Record measurement**. The pole and its $38,600 move to **Proven to keep**. Press the pole number on any card to see its loads, and move **Wind** to see when it falls below the limit.
3. Open **Proven, but order still open** and press **Mark orders stopped** for River. The stopped orders rise. The proven poles do not change.
4. Open **Value review**, set **Discount rate** to `9` and press **Change the discount rate**. Signed quarters keep their numbers and show a **restated by** line with the reason. Press **Load the late export**: 40 stopped orders come back, and only this quarter falls.
5. Press **Download the review workbook** and change the discount rate on its Assumptions sheet. Or press **Use your own files**, choose **some rows in centimetres**, then **Load these files** to see an import stop and offer the fix.

## Why it is built this way

- Value is split in four: agreed, proven, used, booked. A pole counts as used only if it was in the plan, passed on a measured circumference and shell, and its order changed on or after the result date. Whether work changed is a better sign than who logged in, so people are not tracked.
- Doubt is a decision of its own. Every input that nobody measured gets a range. If the worst case passes, keep. If the best case fails, replace. Otherwise the tool names the measurement that settles it and the value that decides. If one is not enough, it says so.
- It does not replace an engineering model. If the export has a safety factor, that factor is used and shown as "from your model".
- There is no language model call, because an engineering check and a money total must be repeatable.

## Technical details

- Python 3.11, FastAPI, DuckDB in memory for the joins and the ledger, openpyxl for the workbook, React with TypeScript, SVG drawings.
- One DuckDB view, `src/polereview/ledger.sql`, has one row for each planned pole. The bars, the lists and the workbook rows all come from it. The workbook works out its totals with its own formulas.
- The strength rule is in `strength.py`. Five hand-worked examples, with links to the rule, are in [docs/WORKED-EXAMPLES.md](docs/WORKED-EXAMPLES.md). The rule values were read on 2026-12-23. New pole sizes are typical class table values. Check both against your current edition.
- Work orders are matched by cleaned number, then by position and circuit, best pairs first. A doubtful pair is listed, never joined.
- Tests cover the worked examples, the two worst corners against a grid for 200 random poles, the break-even value, the money rules, the joins against the known truth, import errors, and the workbook recalculated before and after a rate change. CI prints the time to check 3,000 poles and fails above two seconds.
- Your own files stay in memory, at most 8 MB and 12,000 rows each, and are dropped after an hour without use or when newer sessions need the room. `scripts/make_sample.py` writes the sample from a fixed seed. Its coordinates are in open ocean.
- Not included: a sealed design calculation, guy wires, soil, pole-top bending, sag, trees, a street map, sign-in, crew scheduling, and signing a new quarter inside the app.

```sh
docker build -t pole-deferral-value-review . && docker run -p 8080:8080 pole-deferral-value-review
```
