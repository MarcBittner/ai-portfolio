// Package metal is the line between the controller and real servers: power, disk and network.
// Gateway stands in for the hardware. It behaves as a server's management interface does, which
// knows nothing about Kubernetes, resource versions or customers.
package metal

import (
	"context"
	"errors"
	"fmt"
	"slices"
	"sync"
)

type Phase string

const (
	Clean      Phase = "clean"
	Installing Phase = "installing"
	Running    Phase = "running"
	Wiping     Phase = "wiping"
)

// Op is one command to one server. Term is the sender's leader term; 0 means the sender sent none.
type Op struct {
	Machine  string
	Customer string
	Term     int64
}

// Metal is what the controller may ask of hardware. Inspect says what a server is doing, not for whom.
type Metal interface {
	Inspect(ctx context.Context, machine string) (Phase, error)
	Attach(ctx context.Context, op Op) error
	Install(ctx context.Context, op Op) error
	Wipe(ctx context.Context, op Op) error
	// RaiseTerm makes the gateway refuse every command from an earlier leader term.
	RaiseTerm(ctx context.Context, term int64) error
}

var (
	ErrOldTerm = errors.New("refused: the command comes from an earlier leader term")
	ErrBusy    = errors.New("refused: the server is still being wiped")
)

// Server is the physical truth about one server.
type Server struct {
	Phase   Phase    `json:"phase"`
	Network string   `json:"network"` // customer network it is plugged into; "" is the isolated one
	Disk    []string `json:"disk"`    // customers whose data is on it
}

type Gateway struct {
	mu      sync.Mutex
	term    int64
	servers map[string]*Server
}

func NewGateway(names ...string) *Gateway {
	g := &Gateway{servers: map[string]*Server{}}
	for _, n := range names {
		g.servers[n] = &Server{Phase: Clean}
	}
	return g
}

func (g *Gateway) Inspect(_ context.Context, machine string) (Phase, error) {
	g.mu.Lock()
	defer g.mu.Unlock()
	s, ok := g.servers[machine]
	if !ok {
		return "", fmt.Errorf("no server %s", machine)
	}
	return s.Phase, nil
}

func (g *Gateway) command(op Op, do func(*Server) error) error {
	g.mu.Lock()
	defer g.mu.Unlock()
	if op.Term != 0 && op.Term < g.term {
		return ErrOldTerm
	}
	s, ok := g.servers[op.Machine]
	if !ok {
		return fmt.Errorf("no server %s", op.Machine)
	}
	return do(s)
}

func (g *Gateway) Attach(_ context.Context, op Op) error {
	return g.command(op, func(s *Server) error {
		s.Network = op.Customer
		return nil
	})
}

// Install overwrites the system and restarts the server. Like a real install it does not erase the
// data disks: only Wipe does.
func (g *Gateway) Install(_ context.Context, op Op) error {
	return g.command(op, func(s *Server) error {
		if s.Phase == Wiping {
			return ErrBusy
		}
		s.Phase = Installing
		if !slices.Contains(s.Disk, op.Customer) {
			s.Disk = append(s.Disk, op.Customer)
		}
		return nil
	})
}

// Wipe moves the server to the isolated network at once and erases its disks.
func (g *Gateway) Wipe(_ context.Context, op Op) error {
	return g.command(op, func(s *Server) error {
		*s = Server{Phase: Wiping}
		return nil
	})
}

func (g *Gateway) RaiseTerm(_ context.Context, term int64) error {
	g.mu.Lock()
	defer g.mu.Unlock()
	if term < g.term {
		return ErrOldTerm
	}
	g.term = term
	return nil
}

// Tick finishes the installs and wipes under way, and says whether there were any.
func (g *Gateway) Tick() bool {
	g.mu.Lock()
	defer g.mu.Unlock()
	busy := false
	for _, s := range g.servers {
		switch s.Phase {
		case Installing:
			s.Phase, busy = Running, true
		case Wiping:
			s.Phase, busy = Clean, true
		}
	}
	return busy
}

// Servers returns a copy of the physical truth.
func (g *Gateway) Servers() map[string]Server {
	g.mu.Lock()
	defer g.mu.Unlock()
	out := make(map[string]Server, len(g.servers))
	for n, s := range g.servers {
		c := *s
		c.Disk = slices.Clone(s.Disk)
		out[n] = c
	}
	return out
}
