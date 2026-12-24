# Computed statements in the README, and what was run for them

- "The advice looks at all 480 sets of guards that the settings allow." | tests/RunTest.php:181 | 5 * 2 * 4 * 4 * 3 = 480 by hand; `vendor/bin/phpunit`
- "One more day buys a kinder guard, and fewer real people are turned away." | tests/ReplayTest.php:95 | `vendor/bin/phpunit`, and the same press in a browser against the container: 125 become 25
- "After a few seconds a new worker finishes the job, and no email goes out twice." | tests/RunTest.php:94 | `vendor/bin/phpunit` with a real worker process killed by SIGKILL, and the button in the container
- "Among them it takes the one that turns away the fewest real people." | tests/ReplayTest.php:113 | `vendor/bin/phpunit`: a second reading of the rules, signup by signup, gives the same number
- "No answer yet counts as a no." | tests/RunTest.php:56 | `vendor/bin/phpunit`: 3 yes of 8 let through does not open a network, 4 of 8 does
