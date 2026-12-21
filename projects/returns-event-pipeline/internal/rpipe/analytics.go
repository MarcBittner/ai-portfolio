package rpipe

import (
	"fmt"
	"math"
	"sort"
	"time"
)

type Rule struct {
	Name    string
	After   string
	Missing string
	Limit   time.Duration
	Action  string
}

var Rules = []Rule{
	{"dropped-not-picked-up", "drop_off_scanned", "carrier_pickup", 48 * time.Hour, "Chase the carrier for the location's pickup"},
	{"in-transit-not-received", "carrier_pickup", "warehouse_received", 7 * 24 * time.Hour, "Open a lost-in-transit trace"},
	{"received-not-refunded", "warehouse_received", "refund_issued", 72 * time.Hour, "Re-run the refund job for this return"},
	{"initiated-never-dropped", "return_initiated", "drop_off_scanned", 14 * 24 * time.Hour, "Expire the label and notify the shopper"},
}

type StuckReturn struct {
	ReturnID string  `json:"return_id"`
	Location string  `json:"location"`
	Rule     string  `json:"rule"`
	AgeHours float64 `json:"age_hours"`
	LimitH   float64 `json:"limit_hours"`
	Action   string  `json:"action"`
}

// Stuck lists returns that reached a stage and have waited longer than its limit for the next one.
func (p *Pipeline) Stuck() []StuckReturn {
	p.mu.Lock()
	defer p.mu.Unlock()
	var out []StuckReturn
	for _, r := range p.rets {
		for _, rule := range Rules {
			from, ok := r.Stamps[rule.After]
			if !ok {
				continue
			}
			if r.rank() >= stageRank(rule.Missing) {
				continue
			}
			if age := p.now.Sub(from); age > rule.Limit {
				out = append(out, StuckReturn{r.ID, r.Location, rule.Name, round1(age.Hours()), rule.Limit.Hours(), rule.Action})
			}
		}
	}
	sort.Slice(out, func(i, j int) bool {
		if out[i].AgeHours != out[j].AgeHours {
			return out[i].AgeHours > out[j].AgeHours
		}
		return out[i].ReturnID < out[j].ReturnID
	})
	return out
}

type LocationRollup struct {
	Location   string  `json:"location"`
	DropOffs   int     `json:"drop_offs"`
	PickedUp   int     `json:"picked_up"`
	PickupP50H float64 `json:"drop_to_pickup_p50_h"`
	PickupP90H float64 `json:"drop_to_pickup_p90_h"`
}

type Rollups struct {
	Locations   []LocationRollup `json:"locations"`
	Completed   int              `json:"completed"`
	EndToEndP50 float64          `json:"drop_to_refund_p50_h"`
	EndToEndP90 float64          `json:"drop_to_refund_p90_h"`
	PerDay      map[string]int   `json:"drop_offs_per_day"`
}

func (p *Pipeline) Rollups() Rollups {
	p.mu.Lock()
	defer p.mu.Unlock()
	type acc struct {
		drops  int
		pickup []float64
	}
	by := map[string]*acc{}
	var e2e []float64
	perDay := map[string]int{}
	for _, r := range p.rets {
		d, ok := r.Stamps["drop_off_scanned"]
		if !ok {
			continue
		}
		a := by[r.Location]
		if a == nil {
			a = &acc{}
			by[r.Location] = a
		}
		a.drops++
		perDay[d.Format("2006-01-02")]++
		if c, ok := r.Stamps["carrier_pickup"]; ok {
			a.pickup = append(a.pickup, c.Sub(d).Hours())
		}
		if f, ok := r.Stamps["refund_issued"]; ok {
			e2e = append(e2e, f.Sub(d).Hours())
		}
	}
	out := Rollups{PerDay: perDay, Completed: len(e2e), EndToEndP50: pct(e2e, 50), EndToEndP90: pct(e2e, 90)}
	for loc, a := range by {
		out.Locations = append(out.Locations, LocationRollup{loc, a.drops, len(a.pickup), pct(a.pickup, 50), pct(a.pickup, 90)})
	}
	sort.Slice(out.Locations, func(i, j int) bool {
		if out.Locations[i].DropOffs != out.Locations[j].DropOffs {
			return out.Locations[i].DropOffs > out.Locations[j].DropOffs
		}
		return out.Locations[i].Location < out.Locations[j].Location
	})
	return out
}

func round1(v float64) float64 { return math.Round(v*10) / 10 }

func pct(v []float64, q int) float64 {
	if len(v) == 0 {
		return 0
	}
	s := append([]float64(nil), v...)
	sort.Float64s(s)
	idx := int(math.Ceil(float64(q)/100*float64(len(s)))) - 1
	if idx < 0 {
		idx = 0
	}
	return round1(s[idx])
}

func (r Rollups) String() string {
	return fmt.Sprintf("%d locations, %d completed, p50 %.1fh p90 %.1fh", len(r.Locations), r.Completed, r.EndToEndP50, r.EndToEndP90)
}
