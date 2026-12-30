# Client report check

An assistant drafts a client report about second orders from holiday buyers. Code computes every figure from the order rows, each drafted line is checked against the figures it cites, and only a person can approve it. The shop and its orders are made up.

- Figures: new holiday buyers, how many ordered again, revenue from those orders, median days, other months, and each channel. A buyer counts only when the data covers the whole window.
- Check: each number against the figures cited on the same line, amounts written as words, and "higher" or "lower" between two cited figures. It does not judge causes or advice.
- MCP: `POST /mcp` offers `get_figures` and `check_draft`. No tool approves.
- No model runs in this demo, nothing is stored, standard library only.

Run: `PYTHONPATH=src python3 -m reportcheck` (port 8080). Test: `pip install -e '.[dev]' && pytest -q`.
