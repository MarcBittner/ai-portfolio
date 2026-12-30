# Account Ownership Rules

Territory rules are easy to write and hard to predict. This app applies a set of rules of engagement to a book
of accounts and shows who would own each one, which rule decided, where two rules disagreed and what each rep
gains or loses, then writes the choice down as a decision record.

**Live demo: [account-ownership-rules.demo.tanglement.ai](https://account-ownership-rules.demo.tanglement.ai)**

All companies, reps and figures are invented.

## Try it

1. Press **Guided tour**, or set the rules yourself.
2. Turn **Parent owns subsidiaries** to **Across all regions** and see the families with split ownership fall.
3. Open an account marked **Conflict**, then move a rule up and watch the owner change.
4. Download the decision record, or load your own CSV.

## Rules

| Rule | What it does |
|---|---|
| Parent owns subsidiaries | A subsidiary takes its parent's owner, in the same region or in all |
| Inactivity reassignment | A quiet account goes to the lightest book of the same region and segment; customers and large pipeline can be protected |
| Registered partner deal | The owner stays while the partner's registration is fresh |
| Order of precedence | The higher rule wins and the lower one is reported as a conflict |

Uploaded files are parsed in memory and not stored. No model is used: the same input gives the same owners.

## Run

```
pip install -e ".[dev]" && pytest
python -m ownrules   # http://localhost:8080
```
