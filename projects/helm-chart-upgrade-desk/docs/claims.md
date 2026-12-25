# Claims checked

- "Both chart versions are rendered by Helm itself." | src/upgradedesk/engine.py:138 | pytest rendered the real charts; app run showed the old and new objects
- "Today's state comes from the committed values file." | src/upgradedesk/engine.py:137 | app run: moving the keys cleared the blockers
- "A sync checks the earlier environments again." | src/upgradedesk/app.py:80 | app run: prod refused with "Sync dev first"; pytest test_promotion_needs_order_and_clean_environments passed
- "A risky step is planned by a person." | src/upgradedesk/engine.py:203 | app run on Log search: blocker became planned after the tick
- "There are 3 blockers: two disk settings would be ignored, and a field of the running set would change." | src/upgradedesk/engine.py:142 | app run on the live address: 3 blockers
- "Removed APIs: three are known, for Ingress, PodDisruptionBudget and HorizontalPodAutoscaler." | src/upgradedesk/engine.py:26 | read REMOVED
- "Input: an environment being checked is refused if its values file is over 8000 bytes or holds & or *." | src/upgradedesk/engine.py:59 | read; pytest test_bad_values_are_refused passed
- "Needs Python 3.11 or newer on Linux (x86_64 or arm64); the helm script downloads a Linux program." | get-helm.sh:5 | ran the block on x86_64 Linux

## Not run

- Nothing in Try it was skipped.

## Pictures

Pending: taken later by a script.
