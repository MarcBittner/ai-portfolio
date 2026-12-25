# Claims checked for the README

- "A model may propose a title, a description or a category." | src/catalogmap/repair.py:55 | accept() passed "Down bag with a 960 g fill rating of 20 F." for an item with 960 g weight and 800 fill
- "A held item is left out of the outgoing feed." | src/catalogmap/pipeline.py:148 | ran the eval: two items held; read deliver()
- "A clear disagreement with a known feed category is flagged, not changed." | src/catalogmap/taxonomy.py:125 | search for "garden hose" returned skin care as confident

- "Ranks 27 categories against typed English product words" | src/catalogmap/taxonomy.py:71 | the live demo search reported 27 categories

## Not run

- The server on port 8080: run on another port with the same command.

## Pictures

pending

## Unsure

nothing
