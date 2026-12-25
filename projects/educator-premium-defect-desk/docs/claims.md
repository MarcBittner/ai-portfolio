# Claims

- "The expected test values are typed in by hand." | src/PremiumDesk.Api/Tickets.cs:47 | read Checks(): literal strings
- "The code under test does not work them out, so a patch is not compared with its own output." | src/PremiumDesk.Api/Tickets.cs:66 | read Checks() and Run()
- "Each fault comes with a tempting quick patch." | src/PremiumDesk.Api/Rules.cs:13 | dotnet test, 8 passed: quick fails for all three faults
- "The server runs the tests again on release." | src/PremiumDesk.Api/Program.cs:52 | POST release with Quick on renewal gave 409
- "The code on screen is cut from the file that is compiled." | src/PremiumDesk.Api/Rules.cs:82 | read Source() and the csproj EmbeddedResource
- "You see HTTP 200 and a renewal date of 2029-02-28." | src/PremiumDesk.Api/Program.cs:52 | walked in Chromium: HTTP 200, renews 2029-02-28

## Not run
- Try it on the live address: it answered 302 to the source folder on 2026-12-25. All five steps were walked on a local copy in Chromium.

## Pictures
pending

## Unsure
