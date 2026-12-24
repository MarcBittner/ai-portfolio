# What backs the README

- "For Power utility, invoice holds the banner reads Do not send, and the fee of $120,000 is below the $144,000 delivery cost." | tests/test_readme_numbers.py:14 | worked out by hand in the test header, `pytest tests/test_readme_numbers.py`, and read off the page in a browser
- "The banner now shows discovery at $83,077 and the build capped at $138,462." | tests/test_readme_numbers.py:15 | worked out by hand in the test header, `pytest tests/test_readme_numbers.py`, and read off the page in a browser
- "In the discovery table, on Match invoice to order and receipt, type 99.5 in Prototype accuracy %." | tests/test_readme_numbers.py:18 | typed in a browser at 1360 and 390 px
- "Because says 1182 labelled cases are needed." | tests/test_readme_numbers.py:17 | `pytest -k binomial_sum_written_out` compares the search with the binomial sum for the same pair
- "Agent may changes to Acts alone and discovery falls to $66,462." | tests/test_readme_numbers.py:21 | worked out by hand in the test header, `pytest tests/test_readme_numbers.py`, and read off the page in a browser
- "A mistake that cannot be undone needs a person." | src/sowcheck/rules.py:65 | tried 2,000 labelled cases at 99.5% on the payment step: it stays at Person approves. `pytest -k more_labelled_cases`
- "A target at or above the prototype score is flagged." | src/sowcheck/rules.py:27 | `pytest -k never_be_proven`
- "Rewrites use the discovery facts, and a test tries them against 150 random sets of steps." | tests/test_rules.py:144 | the test, and once by hand over 4,000 random pursuits with other wording, prices and dates: no rewrite was flagged
- "One fixed fee over unproven work is not called ready." | src/sowcheck/rules.py:402 | `pytest -k one_fixed_fee`, and the same 4,000 random pursuits: none was called ready
- "A model draft is checked before it is shown." | src/sowcheck/ai.py:53 | `pytest -k model_draft`, and a stand-in gateway that was honest, false, broken, slow and unreachable. The false draft was refused, the last three gave the rule draft
