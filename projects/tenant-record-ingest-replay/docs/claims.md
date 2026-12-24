# Claims

- "The model proposes and code checks." | internal/server/server.go:183 | live: Try a wrong rule on GLU-SER showed three failed checks and a disabled button; Ask the model passed five checks
- "The test code must be on a short list of five, and the unit factor must be within 1% of the known one." | internal/mapper/mapper.go:48 | read Verify; list at internal/ingest/ingest.go:36; go test ./... passed
- "The server checks again at approval." | internal/server/server.go:199 | read approve; go test ./... passed (TestWrongRuleCannotBeApproved)
- "The model does not choose the customer." | internal/mapper/mapper.go:230 | go test ./... passed (TestModelReplyCannotChooseTenant)
- "A record is logged before it is judged." | internal/ingest/ingest.go:138 | live: Rebuild the store from the log gave a matching checksum
- "Past 100 of them, the oldest is dropped." | internal/server/server.go:92 | read only
- "Press **Resend the whole feed** once: the records are counted as duplicates." | internal/ingest/ingest.go:145 | live: 2,358 sent, 2,358 recognised, checksum unchanged
- "A second copy is skipped even if its values differ." | internal/ingest/ingest.go:144 | read apply: only the key is compared

## Not run

- `go test -race`: no C compiler on this machine; `go test ./...` passed instead.

## Pictures

pending

## Unsure

none
