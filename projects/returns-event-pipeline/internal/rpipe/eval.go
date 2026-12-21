package rpipe

import (
	"fmt"
	"time"
)

type Check struct {
	Name string `json:"name"`
	OK   bool   `json:"ok"`
	Note string `json:"note"`
}

// Bench ingests n synthetic accepted events into a throwaway pipeline and reports events per second.
func Bench(n int) (int, float64) {
	feed := make([]Event, 0, n)
	r := rng(0x9E3779B97F4A7C15)
	for i := 0; len(feed) < n; i++ {
		ret := fmt.Sprintf("B-%07d", i)
		t := Clock.Add(-time.Duration(r.n(500)) * time.Hour)
		feed = append(feed,
			Event{ID: "p" + ret, Source: "portal", ReturnID: ret, Type: "return_initiated", At: t},
			Event{ID: "k" + ret, Source: "kiosk", ReturnID: ret, Type: "drop_off_scanned", At: t.Add(time.Hour), Location: Locations[i%len(Locations)]},
			Event{ID: "c" + ret, Source: "carrier", ReturnID: ret, Type: "carrier_pickup", At: t.Add(10 * time.Hour)})
	}
	feed = feed[:n]
	p := New(Clock)
	start := time.Now()
	for i := 0; i < len(feed); i += 500 {
		end := min(i+500, len(feed))
		p.Ingest(feed[i:end])
	}
	el := time.Since(start).Seconds()
	if el <= 0 {
		el = 1e-9
	}
	return n, float64(n) / el
}

func Eval() []Check {
	var out []Check
	ck := func(name string, ok bool, note string, a ...any) {
		out = append(out, Check{name, ok, fmt.Sprintf(note, a...)})
	}
	feed, exp := SampleFeed()
	p := New(Clock)
	res := p.Ingest(feed)
	sum := 0
	for _, v := range res.Outcomes {
		sum += v
	}
	ck("every event gets exactly one outcome", sum == len(feed) && res.Total == len(feed), "%d events, outcomes %v", len(feed), res.Outcomes)
	ck("planted duplicates are dropped, not applied twice", res.Outcomes[Duplicate] == exp.Duplicates, "planted %d, dropped %d", exp.Duplicates, res.Outcomes[Duplicate])
	ck("planted bad events are rejected with a reason", res.Outcomes[Rejected] == exp.Rejected, "planted %d, rejected %d, reasons %v", exp.Rejected, res.Outcomes[Rejected], res.Reasons)
	ck("same id with a different payload is a conflict", res.Outcomes[Conflict] == exp.Conflicts, "planted %d conflicts, saw %d", exp.Conflicts, res.Outcomes[Conflict])
	ck("out-of-order arrivals still land", res.Late > 0 && res.Late <= exp.Reordered, "%d delayed in the feed, %d arrived after a later stage and were still applied", exp.Reordered, res.Late)

	again := p.Ingest(feed)
	ck("sending the whole feed again changes nothing", again.Outcomes[Applied] == 0, "second pass: %v", again.Outcomes)

	rep := p.Replay()
	ck("state rebuilt from the log in reverse order is identical", rep.Identical, "live %s rebuilt %s over %d events", rep.Live, rep.Rebuilt, rep.Events)

	stuck := p.Stuck()
	got := map[string]int{}
	for _, s := range stuck {
		got[s.Rule]++
	}
	same := len(got) == len(exp.Stuck)
	for k, v := range exp.Stuck {
		if got[k] != v {
			same = false
		}
	}
	ck("stuck returns found match the ones planted", same, "planted %v, found %v", exp.Stuck, got)

	st := p.Stats()
	ck("all planted returns exist", st.Returns == exp.Returns, "%d returns", st.Returns)
	ru := p.Rollups()
	drops := 0
	for _, l := range ru.Locations {
		drops += l.DropOffs
	}
	ck("location roll-up covers every drop-off", drops == st.Returns-st.ByStatus["initiated"], "%d drop-offs across %d locations; %s", drops, len(ru.Locations), ru)
	return out
}
