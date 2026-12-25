# Sentences of the README and what was run for them

- "Shipping all five as asked costs 16.5% of app users a screen." | tests/test_api.py:34 | 12,900 + 1,900 + 16,300 + 6,200 + 2,200 = 39,500 of 240,000 by hand, then the test
- "The advised plan stays at 2.9%, under the limit of 3%." | tests/test_api.py:35 | by hand: 8% of the 35,400 phones that can be patched and the 4,100 that cannot are 6,932 of 240,000, then the test, and read on the page
- "Five app versions crash on the new answer type." | src/releaseplan/sample.py:26 | counted in the sample and on the page: iPhone 6.2 and 5.8, Android 6.2, 6.0 and 5.8
- "In the Thursday check, press Stalled at 45%. The server change is held, and the change gets a new date." | tests/test_api.py:49 | the test, and pressed in a browser at 1360 and 390 px
- "Press the button Reached 92% and the server may change." | tests/test_api.py:51 | the test, and 91% typed in the browser: still held
- "Calls stop at 200 a day for each running server." | src/releaseplan/note.py:10 | tests/test_api.py with the limit set to 0; the count starts again with the server
- "Two visitors cannot change each other's plan." | src/releaseplan/main.py:84 | a changed plan in one browser, the untouched sample in a second one
- "Up to 8 changes and 12 app versions." | src/releaseplan/models.py:88 | a plan of that size, about 3 seconds in a container with half a processor and 192 MB
