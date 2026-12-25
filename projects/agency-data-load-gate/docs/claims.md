# Claims

Paths are inside this project. "Run copy" is a copy of the project installed with `pip install -e ".[dev]"` on Python 3.13.

- "More than 5% failed rows holds back the feature table." | src/loadgate/pipeline.py:129 | live: May held at 15.0%; April published at 2.5%
- "The limit: at 5% or under, the passing rows are published without anyone signing, and the threshold is one fixed number." | src/loadgate/pipeline.py:14 | read the constant and the comparison (greater than); March and April publish with 3 failed rows
- "A renamed column stops the load until the shown mapping is applied." | src/loadgate/pipeline.py:108 | live: April held at enforce_schema, published after Apply approved mapping
- "The mapping is proposed from a list of two known renames, and the page shows it before applying." | src/loadgate/sample.py:14 | live: the page showed site_ref to facility_id and viol_count to violations
- "Releasing a batch with too many failed rows takes a name and a reason." | src/loadgate/pipeline.py:128 | live: a name alone was refused by the page; test covers the server refusing it
- "Published rows trace back to file lines." | src/loadgate/pipeline.py:147 | live: pressed Show source rows and got numbered lines
- "Open the page. The May delivery (bad values) run is already there and reads Held: 18 of 120 rows failed." | src/loadgate/static/index.html:97 | live: verdict Held, 18 of 120

## Not run

- Docker build: no Docker here.
- Download CSV was not clicked; its address was read from the page and the CSV address was called directly.

## Pictures

Pending: a script adds main.webp and after.webp.

## Unsure

Nothing.
