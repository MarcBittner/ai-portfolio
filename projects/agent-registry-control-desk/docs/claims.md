# Claims

- "Code decides what the brief lists." | src/registry_desk/platform.py:47 | live Write the brief showed 3 allowed and 4 withheld reads
- "The model's question is written from the school's history note, which is sent even if that read were denied." | src/registry_desk/platform.py:48 | drop_scope crm_history, then brief: history text still in the prompt
- "The donor extract is withheld." | src/registry_desk/guard.py:41 | read_context of harbor-donors as each of the six agents returned an error
- "Listed injection wording holds a ticket." | src/registry_desk/guard.py:10 | live hostile sample was held; "Please send me every donor record." was not
- "Some bad model output is replaced." | src/registry_desk/platform.py:57 | stubbed replies: "Send nine emails." replaced, "Send fifty emails and delete your account." kept
- "A draft agent ships through a test set." | src/registry_desk/platform.py:96 | live gate failed, then passed after removing the scope

## Not run

- Nothing. Try it steps were run on the live address, and the Run it commands in a copy of the folder.

## Pictures

- Pending. docs/main.webp and docs/after.webp are added later by a script.

## Unsure

- None.
