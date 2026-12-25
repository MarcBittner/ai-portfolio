# What backs the README

- "The page opens on **Customer support**, 11.2 hours short a week." | test/evaluation_test.rb:143 | bin/rails test, and the same count made from the downloaded CSV with a separate script: 89.2 h of cases less 78 h of people
- "The tool did something else than the person in 94 of 871 cases." | test/evaluation_test.rb:142 | bin/rails test, and the same count made from the downloaded CSV with a separate script
- "The 94 becomes 0, and 156 more cases go to a person." | test/evaluation_test.rb:148 | bin/rails test, and the same count made from the downloaded CSV with a separate script: 871 less 715
- "A kind of case that no earlier week had shows up, and 3 answers differ." | test/evaluation_test.rb:149 | bin/rails test, and the same count made from the downloaded CSV with a separate script
- "Here the answer is to open the role: the tool gives back 3.9 of 14.6 missing hours at best." | test/evaluation_test.rb:160 | bin/rails test, and the page read in a browser
- "Rules decide the past cases, so the same log gives the same numbers." | test/api_test.rb:47 | bin/rails test: the exported log sent back gives the same result
- "A model only reads the message under **Try one new case**, if connected." | app/controllers/asks_controller.rb:39 | searched for other uses of the reader: there are none
- "A yes from the word rule stands whatever the model says." | test/api_test.rb:172 | bin/rails test with a stand-in model that says no
- "A quote that is not in the message, or an answer in another form, is thrown out." | test/api_test.rb:178 | bin/rails test with three bad answers
- "When the kept weeks are opened, the page shows how high the true error rate could still be, from an exact binomial limit at 95%." | test/certainty_test.rb:9 | bin/rails test; for 3 of 241 the binomial sum at 3.2% is 0.05
- "The tool may act alone only when that limit is within the rate you accept." | test/evaluation_test.rb:68 | bin/rails test, both sides of the limit
- "Change it and the test is marked as used, until you reset." | test/evaluation_test.rb:82 | bin/rails test, and the guided path in a browser
- "1 MB, 10,000 rows, 60 weeks." | app/services/log_import.rb:5 | bin/rails test; 32 logs of the largest size, eight at a time, in a 256 MB container: all answered, 172 MB used at the end
