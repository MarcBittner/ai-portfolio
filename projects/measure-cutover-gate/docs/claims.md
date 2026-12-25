# Claims checked against the code

- "The gate matches old and new results per patient and measure, not by total rate." | src/cutovergate/gate.py:42 | tests/test_gate.py, local build
- "The limit: it knows three causes, so a difference of another kind is filed under one of them." | src/cutovergate/gate.py:64 | code read of _cause
- "A release also needs the open differences gone." | src/cutovergate/gate.py:96 | live page step 2: tests pass, still blocked
- "A sign-off covers the differences filed under reversed claims." | src/cutovergate/gate.py:81 | tests/test_gate.py::test_sign_off_does_not_cover_other_differences
- "The limit: an unrelated breast screening fault can be filed there too, and 15 random letters pass as a reason." | src/cutovergate/gate.py:74 | local evaluate with fifteen x characters: ready
- "Each of the three causes names a squad and a next step." | src/cutovergate/gate.py:10 | code read

## Numbers
- "The build step runs dbt for the four on and off combinations of the two fixes." | src/cutovergate/build.py:63 | local build

## Not run
- `pip install -e '.[dev]'` was run with uv, then `pytest -q` (6 passed). Try it was walked on the live page.
- `docker build` is not printed and was not run.

## Pictures
pending

## Unsure
none
