package plan

import (
	"errors"
	"strings"
	"testing"
)

func run(t *testing.T, r Request) Result {
	t.Helper()
	res, err := Run(r)
	if err != nil {
		t.Fatal(err)
	}
	return res
}

func row(res Result, place string) CoreRow {
	for _, c := range res.Core {
		if c.Place == place {
			return c
		}
	}
	return CoreRow{}
}

func TestPlacesThatKeepTheirClockMoveAgainstEastern(t *testing.T) {
	res := run(t, Sample())
	for place, want := range map[string][2]string{
		"Eastern":     {"11 AM to 3 PM", "11 AM to 3 PM"},
		"Hawaii":      {"6 AM to 10 AM", "5 AM to 9 AM"},
		"Puerto Rico": {"12 PM to 4 PM", "11 AM to 3 PM"},
		"Arizona":     {"9 AM to 1 PM", "8 AM to 12 PM"},
		"Guam":        {"2 AM to 6 AM", "1 AM to 5 AM"},
	} {
		c := row(res, place)
		if c.Winter != want[0] || c.Summer != want[1] {
			t.Errorf("%s: got %q / %q, want %q", place, c.Winter, c.Summer, want)
		}
	}
	if m := row(res, "Hawaii").Missing; m != 3 {
		t.Errorf("Hawaii misses %v hours in summer, want 3", m)
	}
}

func TestSuggestedCoreBlockNeverKeepsFewerPeopleInside(t *testing.T) {
	r := Sample()
	r.CoreStart, r.CoreEnd = 8, 12
	res := run(t, r)
	if res.Best.Inside <= res.Chosen.Inside {
		t.Fatalf("suggested %+v is not better than %+v", res.Best, res.Chosen)
	}
}

func TestShiftsCoverTheDayAndRespectTheSmallestPool(t *testing.T) {
	res := run(t, Sample())
	for _, q := range res.Quarters {
		for _, d := range q.Designs {
			if !d.Possible {
				continue
			}
			hours, people := 0, 0
			for _, s := range d.Plan {
				l := (s.To - s.From + 24) % 24
				if d.Shifts == 1 {
					l = 24
				}
				hours += l
				people += s.People
				if s.People < Sample().MinPool {
					t.Errorf("quarter %d, %d shifts: pool of %d", q.Quarter, d.Shifts, s.People)
				}
			}
			if hours != 24 || people != q.People {
				t.Errorf("quarter %d, %d shifts: %d hours, %d of %d people", q.Quarter, d.Shifts, hours, people, q.People)
			}
		}
	}
}

func TestGrowthCutsTheWorstNightLoad(t *testing.T) {
	res := run(t, Sample())
	first, last := res.Quarters[0], res.Quarters[4]
	if first.People != 24 || last.People != 72 {
		t.Fatalf("people %d and %d", first.People, last.People)
	}
	a, b := first.Designs[first.Best-1].Worst, last.Designs[last.Best-1].Worst
	if b >= a/3 {
		t.Errorf("night hours %v today, %v in a year", a, b)
	}
	if got := first.Designs[0].Worst; got != 34.1 {
		t.Errorf("one rota of 24: %v night hours a quarter, want 34.1 (91 days x 9 h / 24)", got)
	}
}

func TestTooSmallATeamIsSaidPlainly(t *testing.T) {
	r := Sample()
	r.Today = map[string]int{"east": 3}
	res := run(t, r)
	if res.Quarters[0].Best != 0 || !strings.Contains(res.Agreement, "too small") {
		t.Errorf("best %d\n%s", res.Quarters[0].Best, res.Agreement)
	}
}

func TestBadInputNamesTheField(t *testing.T) {
	r := Sample()
	r.CoreEnd = r.CoreStart
	var fe *FieldError
	if _, err := Run(r); !errors.As(err, &fe) || fe.Field != "coreEnd" {
		t.Errorf("got %v", err)
	}
}

func TestMeetingOutsideTheDayNamesWho(t *testing.T) {
	m := run(t, Sample()).Meetings[2]
	if got := strings.Join(m.Who, "; "); m.Outside != 1 || got != "Hawaii (7 AM to 7:45 AM)" {
		t.Errorf("%d %q", m.Outside, got)
	}
}
