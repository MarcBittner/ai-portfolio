# Claims

- "The counters read 4 matched, 5 need you, 6 charges with no receipt and 4 ready for accounting." | src/Sample.php:11 | Reset on the live address showed these four counters
- "It waits because the card was charged 16.74 more than the printed total." | src/Matching.php:47 | live: R4 reason line read 16.74 higher
- "R4 reads **Approved by you** and 5 charges are ready for accounting." | web/src/model.ts:19 | live: attach, then counters showed 5 ready
- "A journal appears with a debit and a credit for each of the 5 charges." | src/Books.php:33 | live: journal had ten rows for TX-1001 to TX-1005
- "Takes comma-separated rows, up to 200 at a time" | src/Store.php:47 | read the limit of 201 lines including the header
- "**A model reading must be backed by the receipt.**" | src/Reader.php:43 | total 48.00 sent for R4: blocked; live model reading of R4 accepted
- "**Automatic matching needs one clear charge.**" | src/Matching.php:30 | sample data: the two 21.00 cab charges stayed with a person
- "**Attaching by hand needs a written reason.**" | src/Store.php:149 | blank reason refused; a EUR receipt attached to a USD charge with reason "x"
- "**An exported charge is locked.**" | src/Store.php:133 | export twice: second count 0; reject on an exported receipt refused

## Not run

- `docker build`: not needed by any command printed.

## Pictures

- pending

## Unsure

- None.
