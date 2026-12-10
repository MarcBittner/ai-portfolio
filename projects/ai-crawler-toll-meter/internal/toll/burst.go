package toll

import (
	"fmt"
	"math/rand"
	"sync"
	"time"
)

type Burst struct {
	Attempts      int   `json:"attempts"`
	UniqueReads   int   `json:"unique_reads"`
	Records       int   `json:"records"`
	RetriesSeen   int   `json:"retries_absorbed"`
	Billed        int64 `json:"billed_micros"`
	Expected      int64 `json:"expected_micros"`
	NaiveBilled   int64 `json:"naive_billed_micros"`
	Workers       int   `json:"workers"`
	ElapsedMicros int64 `json:"elapsed_us"`
	Exact         bool  `json:"exact"`
}

// RunBurst sends unique paid reads plus retries of a quarter of them through Handle from many goroutines.
func RunBurst(unique, workers int, seed int64) Burst {
	rng := rand.New(rand.NewSource(seed))
	reg := Registry()
	paid := []struct{ token, ip string }{{"ExampleTrainBot", "192.0.2.10"}, {"SampleAnswerBot", "198.51.100.7"}}
	purpose := []string{"training", "answer"}
	b := Burst{UniqueReads: unique, Workers: workers}
	var all []Request
	for i := 0; i < unique; i++ {
		c := rng.Intn(len(paid))
		path := fmt.Sprintf("%sstory-%d", Rates[rng.Intn(len(Rates))].Prefix, rng.Intn(500))
		r := Request{ID: fmt.Sprintf("req-%d", i), Path: path, UserAgent: paid[c].token + "/1.0", IP: paid[c].ip}
		price := Price(path, purpose[c])
		b.Expected += price
		copies := 1
		if i%4 == 0 {
			copies += 1 + rng.Intn(3)
		}
		for j := 0; j < copies; j++ {
			all = append(all, r)
			b.NaiveBilled += price
		}
	}
	rng.Shuffle(len(all), func(i, j int) { all[i], all[j] = all[j], all[i] })
	b.Attempts = len(all)
	l := NewLedger(unique)
	ch := make(chan Request, len(all))
	for _, r := range all {
		ch <- r
	}
	close(ch)
	start := time.Now()
	var wg sync.WaitGroup
	for w := 0; w < workers; w++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for r := range ch {
				Handle(reg, l, r)
			}
		}()
	}
	wg.Wait()
	b.ElapsedMicros = time.Since(start).Microseconds()
	s := l.Statement(0)
	for _, t := range s.Totals {
		b.Records += t.Records
	}
	b.Billed, b.RetriesSeen = s.Micros, s.Retries
	b.Exact = b.Records == unique && b.Billed == b.Expected && b.RetriesSeen == b.Attempts-unique
	return b
}
