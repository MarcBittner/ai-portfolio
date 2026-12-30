# Automation run desk

A small shop's inbox workflow: a web message is mapped, sorted, written to a CRM, routed and
answered. You can break it on purpose and watch it retry, ignore a duplicate, stop for a
person, or fail with a message that says what to fix.

**Live demo: [automation-run-desk.demo.tanglement.ai](https://automation-run-desk.demo.tanglement.ai)**

The shop, people and CRM are made up. Nothing is sent. Sorting uses fixed word rules, not an
AI model, and the workflow is plain code, not a Zapier, Make or n8n scenario.

## Try it

1. Press **Run the workflow** with the ready message. The reply goes out.
2. Pick **Refund request**, run it, then approve or refuse the reply.
3. Under **Break something**, pick a fault and run again. For a renamed field press **Fix the mapping and replay**.
4. Edit the task numbers and press **Rank the tasks**.

## Run it

```
pip install -e .[dev]
pytest
uvicorn rundesk.api:app --port 8080
```
