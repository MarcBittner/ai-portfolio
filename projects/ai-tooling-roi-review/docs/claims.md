# Claims

- "After **Ask the model first**, a note says whether the model's proposal passed or why the code's answer is shown." | src/gate/engine.py:52 | live: rejected proposal note shown
- "A model answer is used only if its cycle-time percentages and its decisions match the ones code computes for each workflow." | src/gate/domain.py:80 | live bad proposals rejected; live model reply with wrong percent rejected
- "A faster workflow is still retired when it crosses either limit." | src/gate/domain.py:48 | live: w3 and w4 retired
- "Three invented sets of measurements" | src/gate/domain.py:28 | live case list
- "Five hand-written wrong answers you can send to the checker" | src/gate/domain.py:100 | pressed all five live: rejected
- "Runs the three cases and five wrong answers and shows each result" | src/gate/evaluate.py:13 | live Eval 8/8
- "The rule: retire when escaped defects rose by more than 10 percent or AI cost per change is above $40." | src/gate/domain.py:48 | read decide(); live run
- "Otherwise keep when the rounded fall in cycle time is 15 percent or more, and trial the rest." | src/gate/domain.py:50 | read decide()
- "Percentages are whole numbers rounded toward minus infinity, so a fall of 14.5 percent counts as 15 and a rise of 10.5 as 10." | src/gate/domain.py:46 | read the integer division
- "After 200 runs, two people using it at once can approve each other's run." | src/gate/api.py:63 | read: run ids repeat after 200

## Not run

- none

## Pictures

pending

## Unsure

- none
