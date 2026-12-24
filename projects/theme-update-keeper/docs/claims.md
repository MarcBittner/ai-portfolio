# What backs the README

- "The update loses 8 of 8 edits: the colour, the delivery bar, the makers' names and more." | tests/RunningSiteTest.php:39 | The test asks the running shop: 8 edits today, 0 after the plain update. Counted by hand with `diff -ru sample/shipped sample/live`: two in style.css, two in functions.php, one in each of four templates.
- "Now 8 of 8 edits are on the shop and the search box is closed." | tests/RunningSiteTest.php:39 | The same test with the combined search form: 8 edits, probe not found. The path was also pressed through in a browser.
- "The edits are back, and so is the hole." | tests/RunningSiteTest.php:45 | Built with "Keep our lines"; the probe came back as an element.
- "Limits: 100,000 characters and 3,000 lines a file." | plugin/src/Rest.php:11 | Pasted 120,000 characters: refused with a sentence. Pasted 2,900 lines: answered in under a second.
- "Checks run one at a time." | plugin/src/Site.php:51 | Five browsers built at the same moment in a 256 MB container; all five got 8 of 8.
