# Answer sign-off bench

A data assistant can be fluent and still report the wrong number, because "revenue" or "active customer"
means something else to the people reading it. This app checks an assistant's answers against questions
and expected answers a customer signed off, before go-live.

**Live demo: [answer-signoff-bench.demo.tanglement.ai](https://answer-signoff-bench.demo.tanglement.ai)**

All companies, people and figures are made-up data. No language model is used.

## Try it

The page opens with a four-step tour.

1. Run the test with nothing agreed. Three of seven questions make the assistant ask first.
2. Set revenue to gross. The answer arrives with its plan, and the test marks it wrong.
3. Apply the agreed definitions. Seven of seven pass.
4. Ask as a West sales rep. Other regions are dropped before anything is counted.

## How it works

- A question is parsed into a measure, a split, a period and filters. An unknown word stops it.
- An ambiguous term needs an agreed definition; without one the app asks.
- The role's access rule is a step of the plan, applied before counting.
- The records behind each answer can be opened.

The parser knows a small vocabulary. It is a test harness for definitions, access and sign-off, not a
general language-to-query system.

## Run it

    pip install -e ".[dev]"
    pytest -q
    uvicorn signoff.api:app --app-dir src --port 8080
