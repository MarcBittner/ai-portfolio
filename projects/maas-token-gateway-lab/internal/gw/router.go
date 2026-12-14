package gw

import (
	"sort"
	"strconv"
	"time"
)

type Candidate struct {
	Endpoint string   `json:"endpoint"`
	Region   string   `json:"region"`
	Score    float64  `json:"score"`
	Why      []string `json:"why"`
	ep       *Endpoint
}

type Skipped struct {
	Endpoint string `json:"endpoint"`
	Reason   string `json:"reason"`
}

type Router struct{ Endpoints []*Endpoint }

func DefaultRouter() *Router {
	var eps []*Endpoint
	for _, r := range []string{"us-west", "us-east", "eu-north"} {
		eps = append(eps, NewEndpoint("chat-s@"+r, r, "chat-s", 8), NewEndpoint("chat-l@"+r, r, "chat-l", 4), NewEndpoint("reasoner-m@"+r, r, "reasoner-m", 4))
	}
	return &Router{Endpoints: eps}
}

func (r *Router) Find(id string) *Endpoint {
	for _, e := range r.Endpoints {
		if e.ID == id {
			return e
		}
	}
	return nil
}

// Rank orders endpoints serving the model by score: spare capacity, prefix-cache hit, then a regional tie-break.
// Open breakers and full endpoints are listed as skipped with the reason, so every choice can be explained.
func (r *Router) Rank(model, sysKey string, now time.Time) ([]Candidate, []Skipped) {
	var cs []Candidate
	var sk []Skipped
	for _, e := range r.Endpoints {
		if e.Model != model {
			continue
		}
		st := e.Snapshot(now)
		switch {
		case st.Breaker == "open":
			sk = append(sk, Skipped{e.ID, "circuit breaker open"})
			continue
		case st.Inflight >= st.Capacity:
			sk = append(sk, Skipped{e.ID, "at capacity, shed"})
			continue
		}
		c := Candidate{Endpoint: e.ID, Region: e.Region, ep: e}
		free := 1 - float64(st.Inflight)/float64(st.Capacity)
		c.Score = 50 * free
		c.Why = append(c.Why, "load "+pct(1-free))
		if e.hasPrefix(sysKey) {
			c.Score += 40
			c.Why = append(c.Why, "prefix cache hit")
		}
		if st.Breaker == "half-open" {
			c.Score -= 30
			c.Why = append(c.Why, "half-open probe")
		}
		cs = append(cs, c)
	}
	sort.SliceStable(cs, func(i, j int) bool { return cs[i].Score > cs[j].Score })
	return cs, sk
}

func pct(f float64) string {
	n := int(f*100 + 0.5)
	return strconv.Itoa(n) + "%"
}
