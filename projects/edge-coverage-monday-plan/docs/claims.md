# What the README says, and where it was checked

- "Read the first line: 47 of 48 sites are up, and 11 of them are not watching." | tests/test_api.py:25 | the test, and the page read in a browser at 1360 and 390 px
- "It loses 2,948 camera hours and breaks 3 promises. "Best order" loses 2,607 and breaks 2." | tests/test_api.py:103 | the test, and both buttons pressed in a browser against the container
- "The plan saves 144 more camera hours and breaks one more promise." | tests/test_api.py:103 | the test, and the control in a browser
- "The frozen picture now stays broken: the repair shows EU video, and nobody else in the EU can do it." | tests/test_api.py:45 | the test, and the control in a browser
- "Tests compare it with brute force on 4 repairs." | tests/test_rules.py:226 | the test: 12 random fleets, both settings of Put first
- "Limits: 30,000 log lines in 10 MB, 400 sites, 31 days, 8 people." | tests/test_api.py:129 | the test, and 30,000 lines sent five times at once to a container with 256 MB: five answers, 114 MB used
- "Large logs: the server reads one log over 1 MB at a time; others wait." | tests/test_api.py:134 | the test, and five at once against the container
