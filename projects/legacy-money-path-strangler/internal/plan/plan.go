// Package plan orders the retirement of legacy endpoints from traffic, money risk and dependencies.
package plan

import (
	"fmt"
	"sort"
)

type Endpoint struct {
	Name      string   `json:"name"`
	TrafficPc int      `json:"traffic_pct"`
	Risk      int      `json:"money_risk"`
	NativePin string   `json:"native_pin"`
	Needs     []string `json:"needs"`
}

type Slice struct {
	ID       string   `json:"id"`
	Endpoint string   `json:"endpoint"`
	Traffic  int      `json:"traffic_pct"`
	Risk     string   `json:"risk"`
	Week     int      `json:"week"`
	Gate     []string `json:"gate"`
	Kill     string   `json:"kill_switch"`
}

var riskName = []string{"none", "low", "medium", "high"}

func Inventory() []Endpoint {
	return []Endpoint{
		{"/v1/search/award", 61, 0, "result list fields", nil},
		{"/v1/alerts", 3, 0, "alert payload", nil},
		{"/v1/member/points", 9, 1, "balance field", nil},
		{"/v1/auth/session", 2, 1, "token shape", nil},
		{"/v1/booking/quote", 14, 2, "total, currency", []string{"/v1/search/award"}},
		{"/v1/booking/create", 6, 3, "ref, status", []string{"/v1/booking/quote"}},
		{"/v1/checkout/pay", 4, 3, "ref, status, total", []string{"/v1/booking/create"}},
		{"/v1/hotel/rebate", 1, 3, "rebate", []string{"/v1/checkout/pay"}},
	}
}

// Order returns slices lowest risk first, then busiest first, never before an endpoint's dependencies.
func Order(inv []Endpoint) ([]Slice, error) {
	left := append([]Endpoint(nil), inv...)
	done := map[string]bool{}
	var out []Slice
	week := 1
	for len(left) > 0 {
		sort.SliceStable(left, func(i, j int) bool {
			if left[i].Risk != left[j].Risk {
				return left[i].Risk < left[j].Risk
			}
			return left[i].TrafficPc > left[j].TrafficPc
		})
		pick := -1
		for i, e := range left {
			ready := true
			for _, n := range e.Needs {
				ready = ready && done[n]
			}
			if ready {
				pick = i
				break
			}
		}
		if pick < 0 {
			return nil, fmt.Errorf("dependency cycle among %d endpoints", len(left))
		}
		e := left[pick]
		left = append(left[:pick], left[pick+1:]...)
		done[e.Name] = true
		id := fmt.Sprintf("S%d", len(out)+1)
		out = append(out, Slice{ID: id, Endpoint: e.Name, Traffic: e.TrafficPc, Risk: riskName[e.Risk], Week: week, Gate: gate(e), Kill: "route flag " + e.Name + " back to legacy"})
		week += 1 + e.Risk/2
	}
	return out, nil
}

func gate(e Endpoint) []string {
	g := []string{"contract test pinned to " + e.NativePin}
	if e.Risk >= 1 {
		g = append(g, "shadow traffic replay shows no unexplained difference")
	}
	if e.Risk >= 2 {
		g = append(g, "reconciliation job clean against processor records")
	}
	if e.Risk >= 3 {
		g = append(g, "idempotency key on every write, retries replayed in test")
	}
	return g
}
