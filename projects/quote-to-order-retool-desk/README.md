# Which internal workflow to retool first, and the first one retooled

A small tool for an IT services firm that serves schools and public agencies. All customers,
quotes, prices and volumes are invented; nothing is sent to a real CRM or ERP.

**Live demo: [quote-to-order-retool-desk.demo.tanglement.ai](https://quote-to-order-retool-desk.demo.tanglement.ai)**

## Try it

1. Change the staff cost per hour. Value and payback move; workflows with weak data stay last.
2. Press **Run the won quotes**. Four become ERP orders, four are held with their reasons. Press again: nothing is posted twice.
3. Approve or send back a held quote with your name and a reason. The audit log keeps it.
4. Ask a procedure question. The answer names its source; with no matching procedure there is no answer.

## How it works

FastAPI and one static page. Ranking and every order check are plain code. The procedure answer
is the article itself, or a model's rephrasing when a gateway is configured, kept only if it
adds no number the article does not hold. State is per visitor and in memory.

## Limits

No real integration, sign-in or database. The volumes and minutes behind the ranking are example inputs.

## Run

    pip install -e ".[dev]" && pytest
    PYTHONPATH=src uvicorn desk.api:app --port 8080
