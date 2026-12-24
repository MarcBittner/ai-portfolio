# Claims

- "The model is asked only after the decision, to explain it." | src/lakeops/api.py:explain | pytest tests/test_core.py
- "No table rows are sent with them." | src/lakeops/api.py:explain | read: the prompt is the incident log, action and next step; log lines name columns and counts
- "Nothing here calls AWS." | src/lakeops | no AWS client in dependencies or imports; pip list of pyproject
