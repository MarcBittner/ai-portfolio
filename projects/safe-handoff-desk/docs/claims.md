# Claims

- "Nothing counts as agreed until you tick it" | tests/SafeHandoff.Tests/ApiTests.cs:273 | dotnet test, Own_message_starts_with_no_yes
- "The step that writes is not shown what is held back." | tests/SafeHandoff.Tests/ModelTests.cs:55 | dotnet test, the request body of the writing call holds none of six held words
- "No model writes to a young person." | src/SafeHandoff/Rules.cs:195 | read; both texts are literals in Text()
- "One key per request keeps the partner at one copy." | tests/SafeHandoff.Tests/ApiTests.cs:89 | dotnet test, silent save then send again leaves one row
- "one test tries 8192 mixes of sample, partner and agreement" | tests/SafeHandoff.Tests/RuleTests.cs:240 | dotnet test; 4 samples, 4 partners, 2 to the power of 9 agreements
- "they caught 3 of 12 new danger messages in the last try" | tests/SafeHandoff.Tests/RuleTests.cs:392 | the 12 messages above that line were sent to the running app before their wordings were added; 9 came back without a stop
- "**I read danger here: stop it** does the same by hand." | src/SafeHandoff/Program.cs:142 | dotnet test, A_person_can_raise_the_stop_the_rules_missed; the send is then refused by the server
