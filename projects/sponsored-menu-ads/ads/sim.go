package ads

import (
	"fmt"
	"math/rand"
	"sort"
	"time"
)

// Mostly edibles shoppers; drinks and vapes have one campaign each.
var browsing = []string{"Edibles", "Edibles", "Edibles", "Edibles", "Edibles", "Edibles", "Edibles", "Drinks", "Vapes", "Vapes"}

// shoppers per hour: a lunch bump and a larger after-work peak.
var traffic = [24]int{10, 5, 5, 5, 5, 10, 20, 40, 80, 150, 220, 300, 380, 320, 260, 260, 340, 440, 500, 420, 320, 220, 120, 50}

type DayRow struct {
	Campaign string `json:"campaign"`
	Brand    string `json:"brand"`
	Budget   int    `json:"daily_budget_cents"`
	Spend    int    `json:"spend_cents"`
	Clicks   int    `json:"clicks"`
	// LastHour is the last hour of the day in which the ad was shown.
	LastHour int     `json:"last_hour_shown"`
	Hourly   [24]int `json:"spend_by_hour_cents"`
}

// Day replays one synthetic day against a fresh server, leaving live data alone.
func Day(pacing bool, seed int64) []DayRow {
	s := New()
	s.Pacing = pacing
	r := rand.New(rand.NewSource(seed))
	rows := map[string]*DayRow{}
	for _, c := range s.campaigns {
		rows[c.ID] = &DayRow{Campaign: c.ID, Brand: s.products[c.ProductID].Brand, Budget: c.DailyBudget, LastHour: -1}
	}
	rate := map[string]float64{}
	for _, c := range s.campaigns {
		rate[c.ID] = c.ClickRate
	}
	for h, n := range traffic {
		s.hour = h
		for i := 0; i < n; i++ {
			d := s.decide(fmt.Sprintf("s%d-%d", h, i), browsing[r.Intn(len(browsing))], 2)
			for _, p := range d.Placements {
				v := s.served[p.Token]
				row := rows[v.campaign]
				row.LastHour = h
				if r.Float64() < rate[v.campaign] {
					res, _ := s.event(p.Token, "click")
					row.Spend += res.Billed
					row.Hourly[h] += res.Billed
					row.Clicks++
				}
			}
		}
	}
	out := make([]DayRow, 0, len(rows))
	for _, c := range s.campaigns {
		out = append(out, *rows[c.ID])
	}
	return out
}

type Speed struct {
	Decisions int     `json:"decisions"`
	P50       float64 `json:"p50_microseconds"`
	P99       float64 `json:"p99_microseconds"`
	PerSecond int     `json:"decisions_per_second"`
}

// Bench times n in-process decisions on a fresh server; network time is not included.
func Bench(n int) Speed {
	s := New()
	took := make([]time.Duration, n)
	start := time.Now()
	for i := range took {
		t := time.Now()
		s.Decide("bench", "", 2)
		took[i] = time.Since(t)
	}
	total := time.Since(start)
	sort.Slice(took, func(i, j int) bool { return took[i] < took[j] })
	us := func(q int) float64 { return float64(took[(n-1)*q/100].Nanoseconds()) / 1000 }
	return Speed{n, us(50), us(99), int(float64(n) / total.Seconds())}
}
