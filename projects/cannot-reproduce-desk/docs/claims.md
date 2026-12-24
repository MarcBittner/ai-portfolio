# Where the README's claims are checked

- "The page says a bug seen 2 in 10 stays hidden that long 45 times in 100." | tests/test_rules.py:27 | pytest; by hand 9*10*11 / (12*13*14) = 990/2184 = 0.453
- "With a planted fault in 1 of 4 answers, a failure very likely shows." | src/reprodesk/assistant.py:23 | by hand 1 - 0.75^15 = 0.987; `test_the_planted_faults_show_as_often_as_planted` counts 2000 answers
- "They look for six known faults and miss others." | src/reprodesk/rules.py:12 | counted the entries of SEVERITY; an answer with an invented phone number passes as clean
- "It weighs each possible failure rate by the reporter's count and asks for tries until a real bug would stay hidden at most 5 times in 100." | src/reprodesk/rules.py:64 | pytest `test_tries_needed`; by hand 18 tries leave 990/21924 = 0.045, 17 leave 990/19656 = 0.0504
- "The server stores nothing." | src/reprodesk/main.py:1 | searched the server code for files and databases: none is written; after a restart of the container the page went on with the tries from the browser
