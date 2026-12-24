# Claims checked
- "A model plan must pass the same checks." | src/mcp_workflow_builder/workflow.py:28 | read validate() and plan(); tests passed
- "The event run simulates writes until you approve." | src/mcp_workflow_builder/api.py:41 | live demo: valid event showed writes simulated
- "Access is tried with a second account." | src/mcp_workflow_builder/workflow.py:142 | live demo: 404 for the other tenant, 403 for read only
- "The offline planner is narrow." | src/mcp_workflow_builder/planner.py:15 | ran the eval: paraphrase 0/3
- "You get a trigger, the condition days_late > 2 and four tool steps." | src/mcp_workflow_builder/planner.py:39 | live demo Build the workflow
- "The customer passes, another tenant gets 404 and a read-only user gets 403." | src/mcp_workflow_builder/backend.py:21 | live demo access test
- "Six tools made from the OpenAPI file, with read or write mark and scope" | src/mcp_workflow_builder/tools.py:24 | live demo tab 1
- "**Signatures:** HMAC-SHA256 over the time and body, with a 300 second window. The same signed event is accepted again inside that window." | src/mcp_workflow_builder/signing.py:6 | read verify(): no store of seen signatures

## Not run
- Run it: run.sh not run; tests and eval ran with PYTHONPATH=src in a shared venv.
- A live model plan was not requested.

## Pictures
- Pending, added by script.

## Unsure
- None.
