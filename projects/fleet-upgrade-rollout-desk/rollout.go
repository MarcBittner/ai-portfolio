package main

import (
	"hash/fnv"
	"math"
	"math/rand"
)

type Stage struct {
	Percent  int     `json:"percent"`
	Requests int     `json:"requests"`
	Errors   int     `json:"errors"`
	Rate     float64 `json:"rate"`
	Passed   bool    `json:"passed"`
}

const sloErrorRate = 0.005

var steps = []struct{ percent, requests int }{{5, 1000}, {25, 5000}, {100, 20000}}

// canary sends simulated traffic through the new version. A request fails when the upstream takes
// longer than the timeout the compiled code asks for.
func canary(name string, p99ms, timeoutMs int) ([]Stage, bool) {
	h := fnv.New64a()
	h.Write([]byte(name))
	r := rand.New(rand.NewSource(int64(h.Sum64())))
	// Log-normal latency whose 99th percentile is p99ms.
	const sigma = 0.8
	mu := math.Log(float64(p99ms)) - 2.326*sigma
	var out []Stage
	for _, st := range steps {
		s := Stage{Percent: st.percent, Requests: st.requests}
		for i := 0; i < st.requests; i++ {
			if math.Exp(mu+sigma*r.NormFloat64()) > float64(timeoutMs) || r.Float64() < 0.0002 {
				s.Errors++
			}
		}
		s.Rate = float64(s.Errors) / float64(s.Requests)
		s.Passed = s.Rate <= sloErrorRate
		out = append(out, s)
		if !s.Passed {
			return out, false
		}
	}
	return out, true
}
