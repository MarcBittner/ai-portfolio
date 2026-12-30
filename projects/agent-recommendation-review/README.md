# Agent Review Desk

An engineer gets advice from an agent about a machine. Before anyone acts on it, they need to see why,
what weakens it, and a way to say no. This is a small working design of that screen. It works on a phone.

The plant, machines and readings are made up.

**Live demo: [agent-recommendation-review.demo.tanglement.ai](https://agent-recommendation-review.demo.tanglement.ai)**

## Try it

1. Press **Guided tour**, or open **Cooling fan F-12** and press **Accept**. It is refused: confidence is low and no evidence was read.
2. Open **E1** to see the readings against their normal band, then decide.
3. Press **How sure are you?** and follow the evidence numbers in the answer.
4. Open **Dashboard** to see your decisions, what you read first and how long you took.
5. Open **Design system** for the colours, states and rules the screens use.

The assistant answers from fixed rules over each record. No language model is called.
Each visitor gets a separate copy of the state, held in memory.

## Run it

```bash
pip install -e ".[dev]" && PYTHONPATH=src python -m agent_review
pytest
```
