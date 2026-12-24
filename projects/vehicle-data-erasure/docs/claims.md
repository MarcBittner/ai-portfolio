# Claims

- "A store's success is checked by reading it." | service.go:203 | live: phone-keys set to says done, keeps data; go test ./... passed (TestStoreThatKeepsDataIsCaughtByReRead)
- "Destroying a key erases the backup." | service.go:192 | live: backup-archive "key destroyed, copies now unreadable: 2"; go test passed (TestBackupCopiesBecomeUnreadableNotDeleted)
- "The key goes last." | service.go:122 | live: voice-transcripts offline left backup-archive held, retry completed
- "Some records are kept for a stated reason." | service.go:183 | live: charging-bills and safety-events "owner and VIN removed"
- "Checks a proposed store against five rules" | standard.go:42 | live: four problems on the proposed design, pass on the corrected one
- "**Limits:** 40 requests until a reset, and data is lost on restart." | service.go:21 | read
- "AES in GCM mode, from the Go standard library" | world.go:129 | read: 32 byte key, cipher.NewGCM

## Not run

- `go run .`: the steps were walked on the live address; `go test ./...` passed here.

## Pictures

pending

## Unsure

none
