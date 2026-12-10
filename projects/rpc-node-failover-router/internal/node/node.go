// Package node simulates blockchain RPC nodes with injectable faults.
package node

import (
	"context"
	"errors"
	"math/rand"
	"sync"
	"time"
)

type Fault string

const (
	Healthy  Fault = "healthy"
	SlowTail Fault = "slow_tail"
	Stale    Fault = "stale_head"
	Erroring Fault = "erroring"
	Down     Fault = "down"
)

var Faults = []Fault{Healthy, SlowTail, Stale, Erroring, Down}

var ErrUpstream = errors.New("upstream returned an internal error")

const (
	BlockTime = 100 * time.Millisecond
	genesis   = 21_000_000
	staleBy   = 40
)

// Chain is the true head that every node is trying to follow.
type Chain struct{ start time.Time }

func NewChain() *Chain { return &Chain{start: time.Now()} }

func (c *Chain) Head() uint64 { return genesis + uint64(time.Since(c.start)/BlockTime) }

type Node struct {
	Name  string
	Base  time.Duration
	Fault Fault

	chain *Chain
	mu    sync.Mutex
	rng   *rand.Rand
}

var fleet = []struct {
	name string
	base time.Duration
}{
	{"us-east-a", 6 * time.Millisecond},
	{"us-west-a", 8 * time.Millisecond},
	{"eu-west-a", 10 * time.Millisecond},
	{"ap-south-a", 12 * time.Millisecond},
}

// Names lists the fleet in routing order.
func Names() []string {
	out := make([]string, len(fleet))
	for i, f := range fleet {
		out[i] = f.name
	}
	return out
}

// Fleet builds four nodes; the one named bad gets the fault.
func Fleet(chain *Chain, bad string, fault Fault, seed int64) []*Node {
	out := make([]*Node, len(fleet))
	for i, f := range fleet {
		n := &Node{Name: f.name, Base: f.base, Fault: Healthy, chain: chain, rng: rand.New(rand.NewSource(seed + int64(i)))}
		if f.name == bad {
			n.Fault = fault
		}
		out[i] = n
	}
	return out
}

func (n *Node) roll() (jitter time.Duration, p float64) {
	n.mu.Lock()
	defer n.mu.Unlock()
	return time.Duration(n.rng.Int63n(int64(4 * time.Millisecond))), n.rng.Float64()
}

// Call answers with the block height the node served from. A stale node succeeds with old data.
func (n *Node) Call(ctx context.Context) (uint64, error) {
	jitter, p := n.roll()
	delay := n.Base + jitter
	var err error
	switch n.Fault {
	case SlowTail:
		if p < 0.2 {
			delay = 220*time.Millisecond + jitter*10
		}
	case Erroring:
		if p < 0.6 {
			err = ErrUpstream
		}
	case Down:
		delay = time.Hour
	}
	t := time.NewTimer(delay)
	defer t.Stop()
	select {
	case <-ctx.Done():
		return 0, ctx.Err()
	case <-t.C:
	}
	if err != nil {
		return 0, err
	}
	head := n.chain.Head()
	if n.Fault == Stale {
		head -= staleBy
	}
	return head, nil
}
