package rpipe

import (
	"fmt"
	"time"
)

// Clock is the fixed "now" of the sample feed so every run, test and screenshot is identical.
var Clock = time.Date(2026, 12, 14, 12, 0, 0, 0, time.UTC)

var Locations = []string{"bar-sm-01", "bar-sm-02", "bar-pdx-01", "bar-aus-01", "bar-den-01", "bar-chi-02",
	"bar-atl-01", "bar-bos-01", "bar-sea-03", "bar-mia-01", "bar-nyc-04", "bar-phx-01"}

type rng uint64

func (r *rng) next() uint64 {
	x := uint64(*r)
	x ^= x << 13
	x ^= x >> 7
	x ^= x << 17
	*r = rng(x)
	return x
}

func (r *rng) n(k int) int { return int(r.next() % uint64(k)) }

// Expected holds what the generator planted, so a check can compare it with what the pipeline found.
type Expected struct {
	Returns     int            `json:"returns"`
	Stuck       map[string]int `json:"stuck"`
	Duplicates  int            `json:"duplicates"`
	Conflicts   int            `json:"conflicts"`
	Rejected    int            `json:"rejected"`
	Reordered   int            `json:"reordered"`
	TotalEvents int            `json:"total_events"`
}

func SampleFeed() ([]Event, Expected) {
	r := rng(88172645463325252)
	exp := Expected{Returns: 400, Stuck: map[string]int{}}
	var feed []Event
	h := func(v int) time.Duration { return time.Duration(v) * time.Hour }
	add := func(id, src, ret, typ string, at time.Time, loc string) {
		feed = append(feed, Event{ID: id, Source: src, ReturnID: ret, Type: typ, At: at, Location: loc})
	}
	for i := 0; i < exp.Returns; i++ {
		ret := fmt.Sprintf("R-%05d", 20100+i)
		loc := Locations[(i*7+r.n(3))%len(Locations)]
		profile := r.n(100)
		var t0 time.Time
		switch {
		case profile < 6:
			t0 = Clock.Add(-h(80 + r.n(120)))
		case profile < 10:
			t0 = Clock.Add(-h(260 + r.n(120)))
		case profile < 13:
			t0 = Clock.Add(-h(200 + r.n(80)))
		case profile < 16:
			t0 = Clock.Add(-h(400 + r.n(100)))
		default:
			t0 = Clock.Add(-h(300 + r.n(300)))
		}
		add("p-"+ret, "portal", ret, "return_initiated", t0, "")
		if profile >= 13 && profile < 16 {
			exp.Stuck["initiated-never-dropped"]++
			continue
		}
		drop := t0.Add(h(1 + r.n(20)))
		add("k-"+ret, "kiosk", ret, "drop_off_scanned", drop, loc)
		if profile < 6 {
			exp.Stuck["dropped-not-picked-up"]++
			continue
		}
		pick := drop.Add(h(4 + r.n(30)))
		add("c-"+ret, "carrier", ret, "carrier_pickup", pick, "")
		if profile < 10 {
			exp.Stuck["in-transit-not-received"]++
			continue
		}
		recv := pick.Add(h(24 + r.n(48)))
		add("w-"+ret, "warehouse", ret, "warehouse_received", recv, "")
		if profile >= 10 && profile < 13 {
			exp.Stuck["received-not-refunded"]++
			continue
		}
		add("f-"+ret, "refunds", ret, "refund_issued", recv.Add(h(2+r.n(40))), "")
	}
	clean := len(feed)
	for i := 0; i < clean; i++ {
		e := feed[i]
		switch k := r.n(100); {
		case k < 5:
			feed = append(feed, e)
			exp.Duplicates++
		case k == 5:
			c := e
			c.At = c.At.Add(h(3))
			feed = append(feed, c)
			exp.Conflicts++
		case k == 6:
			bad := e
			bad.ID = "x-" + e.ID
			if bad.Type == "carrier_pickup" {
				bad.Source = "kiosk"
			} else {
				bad.Source = "carrier"
			}
			feed = append(feed, bad)
			exp.Rejected++
		case k == 7:
			bad := e
			bad.ID = "y-" + e.ID
			bad.At = Clock.Add(h(30 * 24))
			feed = append(feed, bad)
			exp.Rejected++
		case k == 8:
			bad := e
			bad.ID = "z-" + e.ID
			bad.Type = "return_teleported"
			feed = append(feed, bad)
			exp.Rejected++
		}
	}
	sortByTime(feed)
	for i := 0; i < len(feed)-300; i++ {
		if r.n(100) < 6 {
			j := i + 60 + r.n(200)
			e := feed[i]
			copy(feed[i:j], feed[i+1:j+1])
			feed[j] = e
			exp.Reordered++
			i += 3
		}
	}
	exp.TotalEvents = len(feed)
	return feed, exp
}

func sortByTime(f []Event) {
	for i := 1; i < len(f); i++ {
		for j := i; j > 0 && f[j].At.Before(f[j-1].At); j-- {
			f[j], f[j-1] = f[j-1], f[j]
		}
	}
}
