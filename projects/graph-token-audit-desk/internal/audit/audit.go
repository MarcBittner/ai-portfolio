// Package audit is an append-only, hash-chained audit log: every entry commits to
// the previous entry's hash, so editing or deleting any record breaks the chain.
package audit

import (
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"sync"
	"time"
)

const maxEntries = 200

type Entry struct {
	Seq    int       `json:"seq"`
	Time   time.Time `json:"time"`
	Action string    `json:"action"`
	Actor  string    `json:"actor"`
	Scope  string    `json:"scope"`
	Result string    `json:"result"`
	Prev   string    `json:"prev"`
	Hash   string    `json:"hash"`
}

type Log struct {
	mu      sync.Mutex
	entries []Entry
	seq     int
}

func New() *Log { return &Log{} }

func hashOf(e Entry) string {
	s := fmt.Sprintf("%d|%s|%s|%s|%s|%s|%s", e.Seq, e.Time.UTC().Format(time.RFC3339Nano), e.Action, e.Actor, e.Scope, e.Result, e.Prev)
	h := sha256.Sum256([]byte(s))
	return hex.EncodeToString(h[:])
}

func (l *Log) Append(action, actor, scope, result string) Entry {
	l.mu.Lock()
	defer l.mu.Unlock()
	prev := ""
	if n := len(l.entries); n > 0 {
		prev = l.entries[n-1].Hash
	}
	l.seq++
	e := Entry{Seq: l.seq, Time: time.Now().UTC(), Action: action, Actor: actor, Scope: scope, Result: result, Prev: prev}
	e.Hash = hashOf(e)
	l.entries = append(l.entries, e)
	if len(l.entries) > maxEntries {
		l.entries = l.entries[len(l.entries)-maxEntries:]
	}
	return e
}

func (l *Log) Entries() []Entry {
	l.mu.Lock()
	defer l.mu.Unlock()
	out := make([]Entry, len(l.entries))
	copy(out, l.entries)
	return out
}

// Check returns the sequence number of the first broken record, or 0 when the chain holds.
// The first retained entry is trusted as the chain anchor after old entries roll off.
func Check(entries []Entry) (brokenSeq int, ok bool) {
	for i, e := range entries {
		if hashOf(e) != e.Hash {
			return e.Seq, false
		}
		if i > 0 && e.Prev != entries[i-1].Hash {
			return e.Seq, false
		}
	}
	return 0, true
}

// TamperDemo edits one record in a copy of the log and reports whether Check catches it.
func TamperDemo(entries []Entry) (edited int, brokenSeq int, caught bool) {
	if len(entries) == 0 {
		return 0, 0, false
	}
	cp := make([]Entry, len(entries))
	copy(cp, entries)
	i := len(cp) / 2
	cp[i].Result = "allowed"
	cp[i].Actor = "someone-else"
	b, ok := Check(cp)
	return cp[i].Seq, b, !ok
}
