# What backs the README

- "The model cannot approve." | src/reusegate/verdict.py:24 | read the code: the model's phrases reach `judge` only as findings, and a finding can only block. `tests/test_fix.py` gives a clean text with forbidden terms and gets the code `never`
