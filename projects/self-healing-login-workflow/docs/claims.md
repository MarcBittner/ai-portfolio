# Claims

- "The prompt is built from placeholders, not credentials." | src/healer/repair.py:75 | test_prompt_holds_placeholders_only passed; live page showed {{secret:password}}
- "A repair pick is checked before use." | src/healer/repair.py:42 | test_model_pick_is_checked passed; live injected case: off-site pick rejected
- "A repair must pass a fresh run." | src/healer/runner.py:112 | python -m healer.bench: ship true
- "One run makes at most three repairs." | src/healer/runner.py:19 | live form-redesign showed three repairs
- "A repaired Rotate click is held for approval." | src/healer/runner.py:87 | rotate-moved: held on the live page, published after approval
- "Some hostile pages are quarantined." | src/healer/runner.py:112 | injected: quarantined, one attempt, beacon request refused
- "Six page versions are replayed and compared with the expected outcome." | src/healer/bench.py:7 | live benchmark: six rows pass
- "The supplier, its pages and the credentials are invented and live inside the app." | src/healer/vendor.py:1 | read vendor.py

## Not run

- `python -m playwright install --with-deps --only-shell chromium`: the browser download host is refused here. Tests and benchmark ran with an installed Chromium and Playwright 1.63.
- `python3 -m venv` was replaced by `uv venv`, on Python 3.13. `uvicorn` was started locally for a health check; the walkthrough used the live demo.

## Pictures

Pending: a script adds `docs/main.webp` and `docs/after.webp`.

## Unsure

None.
