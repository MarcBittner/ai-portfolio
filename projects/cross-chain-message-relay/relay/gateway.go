package relay

import (
	"crypto/ed25519"
	"crypto/sha256"
	"errors"
	"fmt"
)

var (
	ErrReplay      = errors.New("message already executed")
	ErrQuorum      = errors.New("not enough valid validator signatures")
	ErrUnavailable = errors.New("destination unavailable")
	ErrRoute       = errors.New("message is not addressed to this chain")
)

type Validator struct {
	Index int
	priv  ed25519.PrivateKey
	Pub   ed25519.PublicKey
}

// NewValidators derives keys from fixed seeds so every run is reproducible.
func NewValidators(n int) []Validator {
	vs := make([]Validator, n)
	for i := range vs {
		seed := sha256.Sum256([]byte(fmt.Sprintf("validator-%d", i)))
		priv := ed25519.NewKeyFromSeed(seed[:])
		vs[i] = Validator{Index: i, priv: priv, Pub: priv.Public().(ed25519.PublicKey)}
	}
	return vs
}

type Signature struct {
	Validator int    `json:"validator"`
	Sig       []byte `json:"sig"`
}

func (v Validator) Sign(id string) Signature {
	return Signature{Validator: v.Index, Sig: ed25519.Sign(v.priv, []byte(id))}
}

type Executed struct {
	Message    Message `json:"message"`
	ValidSigs  int     `json:"validSigs"`
	AtDstBlock uint64  `json:"atDstBlock"`
}

type Gateway struct {
	Chain     string
	Threshold int
	pubs      []ed25519.PublicKey
	done      map[string]bool
	Log       []Executed
	Height    uint64
	down      int
}

func NewGateway(chain string, threshold int, vs []Validator) *Gateway {
	g := &Gateway{Chain: chain, Threshold: threshold, done: map[string]bool{}}
	for _, v := range vs {
		g.pubs = append(g.pubs, v.Pub)
	}
	return g
}

// FailNext makes the next n Execute calls return ErrUnavailable.
func (g *Gateway) FailNext(n int) { g.down = n }

func (g *Gateway) Executed(id string) bool { return g.done[id] }

// Execute runs a message once. Signatures are checked against the message ID
// recomputed here, so a tampered payload carries no valid signature.
func (g *Gateway) Execute(m Message, sigs []Signature) error {
	if g.down > 0 {
		g.down--
		return ErrUnavailable
	}
	if m.Dst != g.Chain {
		return ErrRoute
	}
	id := m.ID()
	if g.done[id] {
		return ErrReplay
	}
	seen := map[int]bool{}
	valid := 0
	for _, s := range sigs {
		if s.Validator < 0 || s.Validator >= len(g.pubs) || seen[s.Validator] {
			continue
		}
		seen[s.Validator] = true
		if ed25519.Verify(g.pubs[s.Validator], []byte(id), s.Sig) {
			valid++
		}
	}
	if valid < g.Threshold {
		return fmt.Errorf("%w: %d of %d", ErrQuorum, valid, g.Threshold)
	}
	g.done[id] = true
	g.Height++
	g.Log = append(g.Log, Executed{Message: m, ValidSigs: valid, AtDstBlock: g.Height})
	return nil
}
