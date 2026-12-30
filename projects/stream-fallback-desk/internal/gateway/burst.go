package gateway

import (
	"context"
	"slices"
	"sync"
)

const BurstSize = 40

// Run sends BurstSize requests, eight at a time, all meeting the same fault on the primary.
func (g *Gateway) Run(ctx context.Context, q Request, br *Breaker) Burst {
	b := Burst{Requests: BurstSize}
	var mu sync.Mutex
	var wg sync.WaitGroup
	var first []int64
	slots := make(chan struct{}, 8)
	for i := 0; i < BurstSize; i++ {
		slots <- struct{}{}
		wg.Add(1)
		go func() {
			defer func() { <-slots; wg.Done() }()
			r := g.Do(ctx, q, br, func(Out) {})
			mu.Lock()
			defer mu.Unlock()
			if r.Complete {
				b.Answered++
				first = append(first, r.FirstMS)
			} else {
				b.Failed++
			}
			for _, a := range r.Attempts {
				switch {
				case a.Outcome == "skipped: circuit open":
					b.Skipped++
				case a.Provider == q.Primary:
					b.Calls++
				}
			}
			b.CostUSD += r.CostUSD
			b.WastedUSD += r.WastedUSD
		}()
	}
	wg.Wait()
	slices.Sort(first)
	if n := len(first); n > 0 {
		b.P50MS, b.P95MS = first[(n-1)*50/100], first[(n-1)*95/100]
	}
	return b
}
