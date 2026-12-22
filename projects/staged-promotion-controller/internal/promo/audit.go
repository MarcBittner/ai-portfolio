package promo

import (
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"time"
)

type Entry struct {
	Seq     int64     `json:"seq"`
	At      time.Time `json:"at"`
	Actor   string    `json:"actor"`
	Action  string    `json:"action"`
	Version string    `json:"version"`
	Detail  string    `json:"detail"`
	Prev    string    `json:"prev"`
	Hash    string    `json:"hash"`
}

func (e Entry) digest() string {
	sum := sha256.Sum256([]byte(fmt.Sprintf("%q|%q|%q|%q|%q|%q", e.Prev, e.At.UTC().Format(time.RFC3339Nano), e.Actor, e.Action, e.Version, e.Detail)))
	return hex.EncodeToString(sum[:])
}

// VerifyChain returns the sequence number of the first entry that was altered, removed or reordered, or 0.
func VerifyChain(entries []Entry) int64 {
	prev := ""
	for _, e := range entries {
		if e.Prev != prev || e.Hash != e.digest() {
			return e.Seq
		}
		prev = e.Hash
	}
	return 0
}
