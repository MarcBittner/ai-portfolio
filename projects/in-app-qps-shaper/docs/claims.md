# Claims and what backs them

- "After 40 sends a segment is judged against its known bid rate." | shaping/replay.go:63 | go test ./shaping -run TestAnEstimateLetsGoWhenBidsStop: 39 sends change nothing, 50 do
- "At four standard errors the old evidence is dropped." | shaping/result.go:325 | the same test, 50 sends without a bid against 30% known
- "A fault fills that estimate and leaves the old one alone, so a rollback counts at once." | shaping/replay.go:152 | go test ./shaping -run 'TestSignalAwareIsBackWithinFiveMinutes|TestTheFindingsHoldOnOtherTraffic'
- "The desk picks the share with the smallest loss in its worst hour, as a mean over different traffic." | shaping/result.go:404 | go test ./shaping -run 'TestAdvicePicksTheSmallestWorstLoss|TestCompareAveragesTheDraws'
- "Missing SKAdNetwork data is reported to the SDK team, because only the app can show a signed ad." | rtb/gate.go:287 | go test ./rtb -run TestSkanIsNeverInvented
- "The replay has 240 requests a second and 96 segments a buyer." | shaping/replay.go:9 | by hand: 4 ID states x 6 formats x 4 countries = 96, shaping/buyers.go
- "Below 40 sends the request check calls the worth of a request a guess." | shaping/result.go:172 | go test ./desk -run TestAnEstimateWithoutEvidenceIsMarkedAsAGuess
