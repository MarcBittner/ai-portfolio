# Where the README's claims are checked

- "Send all back unchanged" | src/ReplayDesk/BlindTrial.cs:12 | RunTests.Sending_everything_back_unchanged_does_the_damage_the_plan_avoids
- "Of 13 messages, 2 end up right." | tests/ReplayDesk.Tests/RunTests.cs:8 | the same test names the result of each of the 13 messages
- "The same three tests run against it and against Microsoft's Service Bus emulator: ten deliveries, session order, and a reused message ID that disappears silently." | tests/ReplayDesk.Tests/QueueBehaviourTests.cs:22 | dotnet test with SERVICEBUS_EMULATOR set, against mcr.microsoft.com/azure-messaging/servicebus-emulator
- "For VH-1188 that is $10 a day for 44 days." | tests/ReplayDesk.Tests/PlannerTests.cs:14 | ($12,775 - $9,125) / 365 = $10; September 1 to October 15 = 44 days; $440
- "Of 13 messages, 2 end up right. Each message shows its own result: 6 are lost without an error, and 2 leave one more record at the carrier." | tests/ReplayDesk.Tests/RunTests.cs:8 | RunTests.Sending_everything_back_unchanged_does_the_damage_the_plan_avoids
- "Sending back adds no more double records, but the reused IDs, the late endorsement, the missing transaction and the old double record remain." | tests/ReplayDesk.Tests/RunTests.cs:166 | RunTests.A_function_that_checks_first_adds_no_carrier_record_but_leaves_the_extra_one
- "A dead letter goes only after a check." | src/ReplayDesk/Runner.cs:55 | RunTests.With_the_carrier_down_nothing_is_lost, RunTests.A_new_message_ID_does_not_collide_with_a_dead_letter_that_already_has_it
