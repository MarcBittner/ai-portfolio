// Package guard is the trust boundary under the agent: scope, read-only tools, call budget and kill switch.
// It is checked on every tool call and knows nothing about the model.
package guard

import (
	"errors"
	"fmt"
	"sync"
)

var (
	ErrKilled  = errors.New("kill switch pressed: run stopped")
	ErrBudget  = errors.New("tool-call budget used up")
	ErrScope   = errors.New("account is outside the authorised scope")
	ErrWrite   = errors.New("write tools are not available: this agent is read-only")
	ErrUnknown = errors.New("unknown tool")
)

type Guard struct {
	mu     sync.Mutex
	scope  map[string]bool
	reads  map[string]bool
	budget int
	used   int
	killed bool
}

func New(scope []string, reads []string, budget int) *Guard {
	g := &Guard{scope: map[string]bool{}, reads: map[string]bool{}, budget: budget}
	for _, s := range scope {
		g.scope[s] = true
	}
	for _, r := range reads {
		g.reads[r] = true
	}
	return g
}

func (g *Guard) Kill() { g.mu.Lock(); g.killed = true; g.mu.Unlock() }

func (g *Guard) Killed() bool { g.mu.Lock(); defer g.mu.Unlock(); return g.killed }

func (g *Guard) Used() int { g.mu.Lock(); defer g.mu.Unlock(); return g.used }

// Check authorises one call. account is empty for tools that take none.
func (g *Guard) Check(tool, account string) error {
	g.mu.Lock()
	defer g.mu.Unlock()
	switch {
	case g.killed:
		return ErrKilled
	case !g.reads[tool]:
		if isWrite(tool) {
			return fmt.Errorf("%w (%s)", ErrWrite, tool)
		}
		return fmt.Errorf("%w (%s)", ErrUnknown, tool)
	case account != "" && !g.scope[account]:
		return fmt.Errorf("%w (%s)", ErrScope, account)
	case g.used >= g.budget:
		return ErrBudget
	}
	g.used++
	return nil
}

func isWrite(tool string) bool {
	switch tool {
	case "revoke_access", "disable_key", "delete_resource", "modify_policy", "quarantine_pod":
		return true
	}
	return false
}
