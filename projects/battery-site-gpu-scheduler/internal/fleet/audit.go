package fleet

import (
	"crypto/sha256"
	"encoding/hex"
	"fmt"
)

type Entry struct {
	Seq    int    `json:"seq"`
	Hour   int    `json:"hour"`
	Actor  string `json:"actor"`
	Action string `json:"action"`
	Detail string `json:"detail"`
	Prev   string `json:"prev"`
	Hash   string `json:"hash"`
}

func digest(e Entry) string {
	sum := sha256.Sum256(fmt.Appendf(nil, "%d|%d|%q|%q|%q|%s", e.Seq, e.Hour, e.Actor, e.Action, e.Detail, e.Prev))
	return hex.EncodeToString(sum[:])
}

func (w *World) log(actor, action, detail string) {
	e := Entry{Seq: 1, Hour: w.Hour, Actor: actor, Action: action, Detail: detail}
	if n := len(w.Audit); n > 0 {
		e.Seq, e.Prev = w.Audit[n-1].Seq+1, w.Audit[n-1].Hash
	}
	e.Hash = digest(e)
	w.Audit = append(w.Audit, e)
	if len(w.Audit) > 200 {
		w.Audit = w.Audit[len(w.Audit)-200:]
	}
}

// Verify walks the chain and returns the first sequence number that does not hold, or 0.
func Verify(chain []Entry) int {
	for i, e := range chain {
		if digest(e) != e.Hash || (i > 0 && e.Prev != chain[i-1].Hash) {
			return e.Seq
		}
	}
	return 0
}
