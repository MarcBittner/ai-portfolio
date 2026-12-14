package gw

import (
	"sync"
	"time"
)

type Tenant struct {
	ID    string
	Name  string
	Key   string
	Cap   int64
	Burst int
	RPS   float64

	mu     sync.Mutex
	tokens float64
	last   time.Time
}

type TenantView struct {
	ID    string `json:"id"`
	Name  string `json:"name"`
	Key   string `json:"key"`
	Cap   int64  `json:"prepaid_cap_nano_usd"`
	Burst int    `json:"burst"`
}

// DefaultTenants returns synthetic tenants with public demo keys.
func DefaultTenants() []*Tenant {
	return []*Tenant{
		{ID: "t-acme", Name: "Acme (large prepaid balance)", Key: "demo-key-acme", Cap: 5_000_000_000, Burst: 60, RPS: 30},
		{ID: "t-globex", Name: "Globex (small prepaid balance)", Key: "demo-key-globex", Cap: 1_200_000, Burst: 30, RPS: 10},
		{ID: "t-pico", Name: "Pico (3-request burst limit)", Key: "demo-key-pico", Cap: 5_000_000_000, Burst: 3, RPS: 0.2},
	}
}

func (t *Tenant) allow(now time.Time) bool {
	t.mu.Lock()
	defer t.mu.Unlock()
	if t.last.IsZero() {
		t.tokens = float64(t.Burst)
	} else {
		t.tokens += now.Sub(t.last).Seconds() * t.RPS
		if t.tokens > float64(t.Burst) {
			t.tokens = float64(t.Burst)
		}
	}
	t.last = now
	if t.tokens < 1 {
		return false
	}
	t.tokens--
	return true
}

func (t *Tenant) resetBucket() {
	t.mu.Lock()
	t.last = time.Time{}
	t.mu.Unlock()
}
