// Package shaping decides which bid requests a capped buyer gets, and replays an hour of traffic to compare ways to decide.
package shaping

import "sort"

// Allocate splits a buyer's cap over segments. value is the expected revenue of one request sent,
// volume the requests expected, both per segment. retest is the share of the cap held back to keep
// asking about segments that would get nothing: most of it goes to segments marked in fallen, which
// used to be worth sending, the rest to everything that is dropped. It returns the chance to send per
// segment, and the value of the last request that fits: what one more request would earn. That is 0
// when all fit.
func Allocate(value, volume []float64, fallen []bool, limit, retest float64) ([]float64, float64) {
	order := make([]int, len(value))
	total := 0.0
	for i := range order {
		order[i] = i
		total += volume[i]
	}
	p := make([]float64, len(value))
	if total <= limit {
		for i := range p {
			p[i] = 1
		}
		return p, 0
	}
	sort.SliceStable(order, func(a, b int) bool { return value[order[a]] > value[order[b]] })
	left, cut := limit*(1-retest), 0.0
	for _, i := range order {
		if left <= 0 {
			break
		}
		cut = value[i]
		if volume[i] <= left {
			p[i] = 1
		} else {
			p[i] = left / volume[i]
		}
		left -= volume[i]
	}
	budget := limit * retest
	spent := spread(p, volume, budget*forFallen, func(i int) bool { return fallen[i] })
	spread(p, volume, budget-spent, func(int) bool { return true })
	return p, cut
}

const forFallen = .8

// spread raises the chance of the chosen segments by the same share of what they still drop.
func spread(p, volume []float64, budget float64, chosen func(int) bool) float64 {
	dropped := 0.0
	for i := range p {
		if chosen(i) {
			dropped += volume[i] * (1 - p[i])
		}
	}
	if dropped <= 0 || budget <= 0 {
		return 0
	}
	x := min(1, budget/dropped)
	for i := range p {
		if chosen(i) {
			p[i] += x * (1 - p[i])
		}
	}
	return x * dropped
}
