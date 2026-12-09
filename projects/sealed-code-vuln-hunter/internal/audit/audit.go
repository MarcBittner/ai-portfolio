// Package audit is a hash-chained log: editing or dropping an entry breaks every hash after it.
package audit

import (
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"slices"
	"sync"
	"time"
)

type Entry struct {
	Seq    int    `json:"seq"`
	At     string `json:"at"`
	Actor  string `json:"actor"`
	Action string `json:"action"`
	Result string `json:"result"`
	Hash   string `json:"hash"`
}

type Log struct {
	mu      sync.Mutex
	entries []Entry
}

func digest(prev string, e Entry) string {
	h := sha256.Sum256([]byte(fmt.Sprintf("%s|%d|%s|%q|%q|%q", prev, e.Seq, e.At, e.Actor, e.Action, e.Result)))
	return hex.EncodeToString(h[:])
}

func (l *Log) Add(actor, action, result string) {
	l.mu.Lock()
	defer l.mu.Unlock()
	e := Entry{Seq: len(l.entries) + 1, At: time.Now().UTC().Format(time.RFC3339), Actor: actor, Action: action, Result: result}
	prev := ""
	if n := len(l.entries); n > 0 {
		prev = l.entries[n-1].Hash
	}
	e.Hash = digest(prev, e)
	l.entries = append(l.entries, e)
}

func (l *Log) Entries() []Entry {
	l.mu.Lock()
	defer l.mu.Unlock()
	return slices.Clone(l.entries)
}

// Verify returns the sequence number of the first entry that does not chain, or 0.
func Verify(entries []Entry) int {
	prev := ""
	for i, e := range entries {
		if e.Seq != i+1 || digest(prev, e) != e.Hash {
			return i + 1
		}
		prev = e.Hash
	}
	return 0
}
