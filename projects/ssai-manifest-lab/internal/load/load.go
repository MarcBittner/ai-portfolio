// Package load replays many viewer sessions refreshing live playlists through a worker pool.
package load

import (
	"fmt"
	"sort"
	"sync"
	"time"

	"ssailab/internal/hls"
)

const (
	MaxSessions  = 5000
	MaxRefreshes = 20
	MaxWorkers   = 64
)

type Result struct {
	Mode     string  `json:"mode"`
	Sessions int     `json:"sessions"`
	Requests int     `json:"requests"`
	Workers  int     `json:"workers"`
	Seconds  float64 `json:"seconds"`
	PerSec   float64 `json:"perSec"`
	P50us    float64 `json:"p50us"`
	P95us    float64 `json:"p95us"`
	P99us    float64 `json:"p99us"`
	Errors   int     `json:"errors"`
}

type job struct{ session, refresh int }

// Run issues sessions*refreshes playlist builds. Each session's refreshes must keep media sequence and discontinuity sequence non-decreasing; a violation counts as an error.
func Run(mode string, cache *hls.Cache, sessions, refreshes, workers int) Result {
	sessions, refreshes, workers = clamp(sessions, 1, MaxSessions), clamp(refreshes, 1, MaxRefreshes), clamp(workers, 1, MaxWorkers)
	chans := make([]chan job, workers)
	for i := range chans {
		chans[i] = make(chan job, 2)
	}
	var (
		mu     sync.Mutex
		lats   []float64
		errs   int
		lastSq = make([][2]int, sessions)
		wg     sync.WaitGroup
	)
	start := time.Now()
	for w := 0; w < workers; w++ {
		wg.Add(1)
		jobs := chans[w]
		go func() {
			defer wg.Done()
			var mine []float64
			bad := 0
			for j := range jobs {
				t0 := time.Now()
				set := hls.Build(hls.Options{Session: fmt.Sprintf("viewer-%d", j.session), Device: "tv", At: 3606 + float64(j.refresh)*6, Rung: "720p-2800"}, cache)
				txt := hls.Render(set.Media)
				mine = append(mine, float64(time.Since(t0).Microseconds()))
				if len(txt) == 0 || len(set.Media.Segs) != hls.WindowSegments {
					bad++
				}
				mu.Lock()
				ls := &lastSq[j.session]
				if set.Media.MediaSeq < ls[0] || set.Media.DiscSeq < ls[1] {
					bad++
				}
				ls[0], ls[1] = set.Media.MediaSeq, set.Media.DiscSeq
				mu.Unlock()
			}
			mu.Lock()
			lats = append(lats, mine...)
			errs += bad
			mu.Unlock()
		}()
	}
	// A session is pinned to one worker (session % workers) so its refreshes run in order.
	for r := 0; r < refreshes; r++ {
		for s := 0; s < sessions; s++ {
			chans[s%workers] <- job{s, r}
		}
	}
	for _, c := range chans {
		close(c)
	}
	wg.Wait()
	el := time.Since(start).Seconds()
	sort.Float64s(lats)
	return Result{Mode: mode, Sessions: sessions, Requests: len(lats), Workers: workers, Seconds: el, PerSec: float64(len(lats)) / el,
		P50us: pct(lats, 50), P95us: pct(lats, 95), P99us: pct(lats, 99), Errors: errs}
}

func pct(s []float64, p int) float64 {
	if len(s) == 0 {
		return 0
	}
	return s[(len(s)-1)*p/100]
}

func clamp(v, lo, hi int) int {
	if v < lo {
		return lo
	}
	if v > hi {
		return hi
	}
	return v
}
