# How Claude Code runs a step here

The model has no tools. One step is one `claude` call: the prompt goes in, one JSON object comes out,
and code in `src/refundrun/checks.py` decides whether it counts.

    claude -p --model sonnet --setting-sources "" --strict-mcp-config --tools "" \
      --no-session-persistence --output-format json --system-prompt "$SYSTEM"

`python -m refundrun.record` makes these calls for every setting and saves each prompt, answer,
token count and cost in `src/refundrun/recorded.json`. A changed rule, request or prompt needs a new
recording: the app refuses a prompt it has no answer for, and `pytest` runs every setting.

The written rules are `src/refundrun/sop.md`. Change them there, then the check, then record.
