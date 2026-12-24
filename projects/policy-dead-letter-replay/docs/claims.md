# Where the README's claims are checked

- "Send all back unchanged" | src/ReplayDesk/BlindTrial.cs:12 | RunTests.Sending_everything_back_unchanged_does_the_damage_the_plan_avoids
- "Of 13 messages, 2 end up right." | tests/ReplayDesk.Tests/RunTests.cs:8 | the same test names the result of each of the 13 messages
- "The same three tests run against it and against Microsoft's Service Bus emulator: ten deliveries, session order, and a reused message ID that disappears silently." | tests/ReplayDesk.Tests/QueueBehaviourTests.cs:22 | dotnet test with SERVICEBUS_EMULATOR set, against mcr.microsoft.com/azure-messaging/servicebus-emulator
- "For VH-1188 that is $10 a day for 44 days." | tests/ReplayDesk.Tests/PlannerTests.cs:14 | ($12,775 - $9,125) / 365 = $10; September 1 to October 15 = 44 days; $440
