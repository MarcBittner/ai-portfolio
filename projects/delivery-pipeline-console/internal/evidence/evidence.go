// Package evidence is a hash-chained record of what happened in one run.
package evidence

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
)

type Event struct {
	Seq    int    `json:"seq"`
	At     string `json:"at"`
	Type   string `json:"type"`
	Step   string `json:"step,omitempty"`
	Actor  string `json:"actor,omitempty"`
	Detail string `json:"detail,omitempty"`
	Prev   string `json:"prev"`
	Hash   string `json:"hash"`
}

func sum(e Event) string {
	e.Hash = ""
	b, _ := json.Marshal(e)
	h := sha256.Sum256(b)
	return hex.EncodeToString(h[:])
}

func Append(chain []Event, e Event) []Event {
	e.Seq, e.Prev = len(chain)+1, ""
	if len(chain) > 0 {
		e.Prev = chain[len(chain)-1].Hash
	}
	e.Hash = sum(e)
	return append(chain, e)
}

// Verify returns the sequence number of the first broken record, or 0 when the chain holds.
func Verify(chain []Event) int {
	prev := ""
	for i, e := range chain {
		if e.Seq != i+1 || e.Prev != prev || e.Hash != sum(e) {
			return i + 1
		}
		prev = e.Hash
	}
	return 0
}
