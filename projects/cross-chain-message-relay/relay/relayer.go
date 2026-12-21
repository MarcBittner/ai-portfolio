package relay

import (
	"errors"
	"strconv"
)

type Status string

const (
	Waiting    Status = "waiting"
	Delivered  Status = "delivered"
	DeadLetter Status = "dead-letter"
)

type Entry struct {
	Tick    int    `json:"tick"`
	Kind    string `json:"kind"`
	Message string `json:"message,omitempty"`
	Detail  string `json:"detail"`
}

type pending struct {
	attempts int
	due      int
	status   Status
}

// Relayer moves confirmed messages from Src to Dst. Time is a tick counter
// advanced by Step, so retry and backoff behaviour is deterministic and tests
// never sleep.
type Relayer struct {
	Src           *Chain
	Dst           *Gateway
	Validators    []Validator
	Offline       map[int]bool
	Corrupt       map[int]bool
	Confirmations uint64
	MaxAttempts   int
	Trace         []Entry

	tick     int
	state    map[string]*pending
	Attempts int
}

func NewRelayer(src *Chain, dst *Gateway, vs []Validator, confirmations uint64, maxAttempts int) *Relayer {
	return &Relayer{Src: src, Dst: dst, Validators: vs, Confirmations: confirmations, MaxAttempts: maxAttempts,
		Offline: map[int]bool{}, Corrupt: map[int]bool{}, state: map[string]*pending{}}
}

func (r *Relayer) Tick() int { return r.tick }

func (r *Relayer) log(kind, msg, detail string) {
	if len(msg) > 8 {
		msg = msg[:8]
	}
	r.Trace = append(r.Trace, Entry{Tick: r.tick, Kind: kind, Message: msg, Detail: detail})
}

// Restart models a crash: the in-memory delivery state is lost.
func (r *Relayer) Restart() {
	r.state = map[string]*pending{}
	r.log("restart", "", "relayer restarted, delivery state lost; it will rescan the source chain")
}

func (r *Relayer) collect(m Message) []Signature {
	id := m.ID()
	var sigs []Signature
	for _, v := range r.Validators {
		if r.Offline[v.Index] {
			continue
		}
		s := v.Sign(id)
		if r.Corrupt[v.Index] {
			s.Sig[0] ^= 0xff
		}
		sigs = append(sigs, s)
	}
	return sigs
}

func backoff(attempt int) int {
	d := 1 << attempt
	if d > 8 {
		d = 8
	}
	return d
}

// Step advances one tick and tries every confirmed, due message once.
func (r *Relayer) Step() {
	r.tick++
	for _, m := range r.Src.Events() {
		id := m.ID()
		p := r.state[id]
		if p == nil {
			if r.Src.Confirmations(m) < r.Confirmations {
				continue
			}
			p = &pending{status: Waiting, due: r.tick}
			r.state[id] = p
			r.log("seen", id, "confirmed: "+strconv.FormatUint(r.Src.Confirmations(m), 10)+" blocks deep")
		}
		if p.status != Waiting || p.due > r.tick {
			continue
		}
		p.attempts++
		r.Attempts++
		err := r.Dst.Execute(m, r.collect(m))
		switch {
		case err == nil:
			p.status = Delivered
			r.log("delivered", id, "executed on "+r.Dst.Chain+" with quorum")
		case errors.Is(err, ErrReplay):
			p.status = Delivered
			r.log("already-done", id, "destination refused a repeat; treated as delivered")
		default:
			if p.attempts >= r.MaxAttempts {
				p.status = DeadLetter
				r.log("dead-letter", id, err.Error()+"; gave up after "+strconv.Itoa(p.attempts)+" attempts")
				continue
			}
			p.due = r.tick + backoff(p.attempts)
			r.log("retry", id, err.Error()+"; attempt "+strconv.Itoa(p.attempts)+", next in "+strconv.Itoa(backoff(p.attempts))+" ticks")
		}
	}
}

func (r *Relayer) StatusOf(id string) (Status, bool) {
	p, ok := r.state[id]
	if !ok {
		return "", false
	}
	return p.status, true
}
