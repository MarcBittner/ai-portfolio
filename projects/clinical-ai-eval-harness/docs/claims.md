# Claims behind the README

- "A grader below 85% agreement or a kappa of 0.70 is refused." | src/clinical_eval/graders.py:162 | live page: naive-judge run refused; clinical-eval --judge naive-judge exit 2.
- "With De-cue records ticked, lines with known answer cues are removed before scoring." | src/clinical_eval/decue.py:18 | tests/test_core.py test_decue_removes_every_cue; v4-key-reader passed unticked and was blocked ticked on the live page.
- "The gate blocks a core slice under 0.70, or a slice more than 0.05 below the baseline." | src/clinical_eval/evaluate.py:144 | live page and command line: v3-audio-light blocked on audio and multimodal.
- "A label scores the share of the three doctors who agree with it." | src/clinical_eval/evaluate.py:55 | tests/test_core.py test_contested_case_gets_partial_credit.
- "The model button does not change the score." | src/clinical_eval/api.py:149 | live page: a fallback model answered; the endpoint returns a verdict and stores no run.
- "The limit: the grader that passes still disagrees with them 13.3% of the time." | src/clinical_eval/graders.py:162 | calibrate('rubric-judge') gives error_rate 0.1333; live page showed 13.3%.
- "Records: 80, with 20 in each of the note, scan, audio and multimodal slices. 8 are contested, and 60 carry an answer-key header." | src/clinical_eval/data.py:373 | counted with build_dataset(); live leak audit 60 of 80.

## Not run
- Try it step 5 was run on a local copy only, not on the live demo, because it changes data that visitors share.
- The Docker image was not built; the README does not use it.

## Pictures
pending (docs/main.webp and docs/after.webp are added by a script).

## Unsure
- none
