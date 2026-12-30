# Field evidence check

A lender, insurer or grant office has to decide something about a physical asset. This tool says whether the field evidence on file is good enough to do it, and if not, what to capture next.

Live: https://field-evidence-check.demo.tanglement.ai

Three cases: utility poles (wildfire cover), bridges (lender diligence) and fiber builds (as-built certification).

Each fact an asset needs is judged on its captures: seal intact, accepted method, close enough to the asset, recent enough, and in agreement with other good captures. Only then is the value compared with the bar. A decided asset gets a certificate that chains the seals of the captures used. Blocked assets get a capture list, ranked by money unblocked per dollar of field visit.

All data, amounts, visit costs and thresholds are made up. They are not engineering standards. There is no model call. Seals are plain SHA-256 made by the server, so they show an edit to a record; they do not prove who captured it.

Nothing a visitor enters is stored; records live in the browser page.

## Run

    pip install -e '.[dev]'
    pytest -q
    python -m fieldcheck    # http://localhost:8080
