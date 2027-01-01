# lastgood

Compare a new CSV file with the last good one. It says in plain words what changed: columns, kinds of
values, number of rows, empty cells and doubled rows. It needs Python 3.11 and nothing else, and no
network.

```bash
pip install lastgood-1.0.0-py3-none-any.whl
lastgood accept orders.csv          # remember this file as the last good one
lastgood check orders_today.csv     # say what changed since then
lastgood compare old.csv new.csv    # compare two files without remembering anything
lastgood history                    # list earlier checks
```

Exit status: 0 nothing changed, 1 something changed, 2 the file could not be read. `--json` prints the
result for another program.

## What it reports

- **Columns** added and removed. A rename is stated as a fact only when the new column holds, in the
  rows the earlier file had, the same values in the same order, the values are not all equal, and no
  other column could be meant. Otherwise it gives both readings.
- **Kinds of values**: whole number, decimal number, date written three ways, date and time, yes or no,
  text. One cell of a new kind is reported with its row. "007" counts as text.
- **Rows and empty cells.**
- **Doubled rows**: exact copies of an earlier row.
- **Team rules** from `lastgood-rules.json`, if the file is there:
  `{"ignore": ["exported_at"], "required": ["order_id"], "no_empty": ["email"]}`

## Size

The file is read one row at a time, never as a whole. Doubled rows are found through 64 temporary
files of 24 bytes a row, and only one of them is in memory at once.

## What it keeps

`lastgood.json` holds counts and fingerprints of the last good file, never a value from it.
`lastgood-history.jsonl` holds the findings of each check, and a finding can quote one cell.

## Versions

Versions follow [semantic versioning](https://semver.org/). Version 1.0.0.

## Tests

```bash
pip install pytest && pytest
```

MIT licence.

## Measured

A made-up 200 MB file of 2,918,885 rows: at most 27 MB of memory, 46 seconds for one check, on a 28-core
x86_64 Linux virtual machine with Python 3.12.
