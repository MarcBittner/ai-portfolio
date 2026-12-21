package relay

import (
	"crypto/ed25519"
	"crypto/sha256"
	"errors"
	"fmt"
)

const (
	MaxTicks    = 40
	MaxMessages = 10
)

type Params struct {
	Messages          int    `json:"messages"`
	Confirmations     uint64 `json:"confirmations"`
	Threshold         int    `json:"threshold"`
	Validators        int    `json:"validators"`
	ExtraMine         uint64 `json:"extraMine"`
	DstFailures       int    `json:"dstFailures"`
	MaxAttempts       int    `json:"maxAttempts"`
	ReorgAtTick       int    `json:"reorgAtTick"`
	ReorgDepth        uint64 `json:"reorgDepth"`
	OfflineValidators int    `json:"offlineValidators"`
	CorruptValidators int    `json:"corruptValidators"`
	CrashAtTick       int    `json:"crashAtTick"`
	Attack            bool   `json:"attack"`
}

type Scenario struct {
	ID     string `json:"id"`
	Title  string `json:"title"`
	Story  string `json:"story"`
	Expect string `json:"expect"`
	Params Params `json:"params"`
}

type Check struct {
	Name   string `json:"name"`
	Pass   bool   `json:"pass"`
	Detail string `json:"detail"`
}

type Result struct {
	Params   Params     `json:"params"`
	Trace    []Entry    `json:"trace"`
	Checks   []Check    `json:"checks"`
	Executed []Executed `json:"executed"`
	Attempts int        `json:"attempts"`
	AllPass  bool       `json:"allPass"`
}

func Scenarios() []Scenario {
	base := Params{Messages: 3, Confirmations: 3, Threshold: 2, Validators: 3, ExtraMine: 3, MaxAttempts: 5}
	with := func(f func(*Params)) Params { p := base; f(&p); return p }
	return []Scenario{
		{ID: "happy-path", Title: "Three transfers, normal conditions",
			Story:  "Three messages leave chain A. The relayer waits until each is 3 blocks deep, gathers 2 of 3 validator signatures and delivers to chain B.",
			Expect: "All four invariants hold; three executions.", Params: base},
		{ID: "flaky-destination", Title: "Destination fails the first deliveries",
			Story:  "Chain B refuses the first four calls. The relayer backs off 2, 4, 8 ticks and tries again; nothing is lost and nothing runs twice.",
			Expect: "All invariants hold; retries visible in the trace.", Params: with(func(p *Params) { p.DstFailures = 4 })},
		{ID: "relayer-crash", Title: "Relayer crashes right after delivering",
			Story:  "The relayer loses its memory after delivery, rescans the source chain and delivers every message again. The gateway recognises each repeat.",
			Expect: "Exactly-once still holds; repeats show as already-done.", Params: with(func(p *Params) { p.CrashAtTick = 1 })},
		{ID: "replay-and-forgery", Title: "Replay, tampered payload and forged signatures",
			Story:  "After normal delivery an attacker resubmits an executed message, edits a payload under the old signatures, and signs with a key that is not a validator.",
			Expect: "All three attacks are refused; execution count unchanged.", Params: with(func(p *Params) { p.Attack = true })},
		{ID: "reorg-strong-finality", Title: "Source chain reorganises, 3 confirmations required",
			Story:  "A message sits 2 blocks deep when the source chain rewinds 2 blocks and drops it. The relayer was still waiting for the third confirmation.",
			Expect: "Nothing executes; no phantom transfer.",
			Params: with(func(p *Params) { p.Messages = 1; p.ExtraMine = 0; p.ReorgAtTick = 2; p.ReorgDepth = 2 })},
		{ID: "reorg-weak-finality", Title: "Same reorg, only 1 confirmation required",
			Story:  "The identical reorganisation, but the relayer delivers after a single confirmation. The transfer executes on chain B for a message that no longer exists on chain A.",
			Expect: "The no-phantom invariant FAILS. This case exists to show why the confirmation depth is a safety parameter.",
			Params: with(func(p *Params) {
				p.Messages = 1
				p.Confirmations = 1
				p.ExtraMine = 0
				p.ReorgAtTick = 2
				p.ReorgDepth = 2
			})},
		{ID: "validators-down", Title: "Two of three validators unavailable or corrupt",
			Story:  "One validator is offline and one returns a corrupt signature. Only one valid signature exists, below the threshold of 2, so the relayer retries and finally dead-letters.",
			Expect: "Safety holds: nothing executes. Each message is accounted for as dead-lettered.",
			Params: with(func(p *Params) { p.OfflineValidators = 1; p.CorruptValidators = 1; p.MaxAttempts = 4 })},
	}
}

func ScenarioByID(id string) (Scenario, bool) {
	for _, s := range Scenarios() {
		if s.ID == id {
			return s, true
		}
	}
	return Scenario{}, false
}

func (p Params) Validate() error {
	switch {
	case p.Messages < 1 || p.Messages > MaxMessages:
		return fmt.Errorf("messages must be 1 to %d", MaxMessages)
	case p.Validators < 1 || p.Validators > 7:
		return errors.New("validators must be 1 to 7")
	case p.Threshold < 1 || p.Threshold > p.Validators:
		return errors.New("threshold must be 1 to the number of validators")
	case p.Confirmations < 1 || p.Confirmations > 12:
		return errors.New("confirmations must be 1 to 12")
	case p.MaxAttempts < 1 || p.MaxAttempts > 10:
		return errors.New("maxAttempts must be 1 to 10")
	case p.DstFailures < 0 || p.DstFailures > 30:
		return errors.New("dstFailures must be 0 to 30")
	case p.OfflineValidators < 0 || p.CorruptValidators < 0 || p.OfflineValidators+p.CorruptValidators > p.Validators:
		return errors.New("offline plus corrupt validators exceed the validator set")
	case p.ReorgDepth > 8 || p.ReorgAtTick < 0 || p.ReorgAtTick > MaxTicks || p.CrashAtTick < 0 || p.CrashAtTick > MaxTicks:
		return errors.New("reorg depth up to 8; ticks 0 to 40")
	case p.ExtraMine > 20:
		return errors.New("extraMine must be at most 20")
	}
	return nil
}

func Run(p Params) (Result, error) {
	if err := p.Validate(); err != nil {
		return Result{}, err
	}
	src := NewChain("chain-a")
	vs := NewValidators(p.Validators)
	gw := NewGateway("chain-b", p.Threshold, vs)
	gw.FailNext(p.DstFailures)
	r := NewRelayer(src, gw, vs, p.Confirmations, p.MaxAttempts)
	for i := 0; i < p.OfflineValidators; i++ {
		r.Offline[i] = true
	}
	for i := 0; i < p.CorruptValidators; i++ {
		r.Corrupt[p.OfflineValidators+i] = true
	}
	note := func(kind, msg, detail string) {
		if len(msg) > 8 {
			msg = msg[:8]
		}
		r.Trace = append(r.Trace, Entry{Tick: r.tick, Kind: kind, Message: msg, Detail: detail})
	}
	for i := 0; i < p.Messages; i++ {
		m := src.Send("chain-b", fmt.Sprintf("user-%d", i+1), fmt.Sprintf("transfer %d tokens", 10*(i+1)))
		src.Mine(1)
		note("send", m.ID(), fmt.Sprintf("chain-a block %d, nonce %d", m.Block, m.Nonce))
	}
	src.Mine(p.ExtraMine)
	for t := 1; t <= MaxTicks; t++ {
		if p.ReorgAtTick == t && p.ReorgDepth > 0 {
			r.tick = t - 1
			dropped := src.Reorg(p.ReorgDepth)
			note("reorg", "", fmt.Sprintf("chain-a rewound %d blocks to height %d; %d message(s) dropped", p.ReorgDepth, src.Height, len(dropped)))
		}
		r.Step()
		if p.CrashAtTick == t {
			r.Restart()
		}
	}
	r.tick = MaxTicks
	attacksAccepted := 0
	if p.Attack && len(gw.Log) > 0 {
		attacksAccepted = attack(r, gw, vs)
	}
	res := Result{Params: p, Trace: r.Trace, Executed: gw.Log, Attempts: r.Attempts}
	res.Checks = check(r, src, gw, p, attacksAccepted)
	res.AllPass = true
	for _, c := range res.Checks {
		res.AllPass = res.AllPass && c.Pass
	}
	return res, nil
}

func attack(r *Relayer, gw *Gateway, vs []Validator) int {
	orig := gw.Log[0].Message
	accepted := 0
	good := make([]Signature, 0, len(vs))
	for _, v := range vs {
		good = append(good, v.Sign(orig.ID()))
	}
	try := func(label string, m Message, sigs []Signature) {
		err := gw.Execute(m, sigs)
		if err == nil {
			accepted++
			r.Trace = append(r.Trace, Entry{Tick: MaxTicks, Kind: "attack-accepted", Message: m.ID()[:8], Detail: label + ": ACCEPTED"})
			return
		}
		r.Trace = append(r.Trace, Entry{Tick: MaxTicks, Kind: "attack-refused", Message: m.ID()[:8], Detail: label + ": refused, " + err.Error()})
	}
	try("replay of an executed message", orig, good)
	tampered := orig
	tampered.Payload = "transfer 1000000 tokens"
	try("edited payload under the old signatures", tampered, good)
	seed := sha256.Sum256([]byte("attacker"))
	priv := ed25519.NewKeyFromSeed(seed[:])
	fresh := orig
	fresh.Nonce += 1000
	forged := make([]Signature, 0, len(vs))
	for i := range vs {
		forged = append(forged, Signature{Validator: i, Sig: ed25519.Sign(priv, []byte(fresh.ID()))})
	}
	try("new message signed by a non-validator key", fresh, forged)
	return accepted
}

func check(r *Relayer, src *Chain, gw *Gateway, p Params, attacksAccepted int) []Check {
	var out []Check

	ids := map[string]int{}
	for _, e := range gw.Log {
		ids[e.Message.ID()]++
	}
	dup := 0
	for _, n := range ids {
		if n > 1 {
			dup++
		}
	}
	out = append(out, Check{"Exactly once", dup == 0,
		fmt.Sprintf("%d executions, %d distinct messages, %d executed twice", len(gw.Log), len(ids), dup)})

	phantom := 0
	for _, e := range gw.Log {
		if !src.Has(e.Message.ID()) {
			phantom++
		}
	}
	out = append(out, Check{"No phantom transfer", phantom == 0,
		fmt.Sprintf("%d executed message(s) no longer exist on the source chain", phantom)})

	weak := 0
	for _, e := range gw.Log {
		if e.ValidSigs < p.Threshold {
			weak++
		}
	}
	out = append(out, Check{"Quorum on every execution", weak == 0 && attacksAccepted == 0,
		fmt.Sprintf("%d execution(s) below threshold %d, %d attack(s) accepted", weak, p.Threshold, attacksAccepted)})

	open := 0
	for _, m := range src.Events() {
		if src.Confirmations(m) < p.Confirmations {
			continue
		}
		st, ok := r.StatusOf(m.ID())
		if !ok || st == Waiting {
			open++
			continue
		}
		if (st == Delivered) != gw.Executed(m.ID()) {
			open++
		}
	}
	out = append(out, Check{"Every confirmed message accounted for", open == 0,
		fmt.Sprintf("%d confirmed message(s) neither delivered nor dead-lettered", open)})
	return out
}
