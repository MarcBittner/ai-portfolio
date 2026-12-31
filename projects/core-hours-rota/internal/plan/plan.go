// Package plan works out core hours, meetings and on-call shifts for a team spread over US time zones.
package plan

import (
	"fmt"
	"math"
	"strings"
	"sync"
	"time"
	_ "time/tzdata"
)

type Place struct {
	ID   string `json:"id"`
	Name string `json:"name"`
	Zone string `json:"zone"`
}

var Places = []Place{
	{"east", "Eastern", "America/New_York"},
	{"central", "Central", "America/Chicago"},
	{"mountain", "Mountain", "America/Denver"},
	{"arizona", "Arizona", "America/Phoenix"},
	{"pacific", "Pacific", "America/Los_Angeles"},
	{"alaska", "Alaska", "America/Anchorage"},
	{"hawaii", "Hawaii", "Pacific/Honolulu"},
	{"puertorico", "Puerto Rico", "America/Puerto_Rico"},
	{"guam", "Guam", "Pacific/Guam"},
}

const (
	nightFrom = 22
	nightTo   = 7
	maxPeople = 500
)

var seasons = [2]time.Time{
	time.Date(2027, 1, 13, 0, 0, 0, 0, time.UTC),
	time.Date(2027, 7, 14, 0, 0, 0, 0, time.UTC),
}

// offsets[season][place] is the place's local time minus Eastern time, in hours.
var offsets = loadOffsets()

func loadOffsets() (o [2][]int) {
	east, err := time.LoadLocation("America/New_York")
	if err != nil {
		panic(err)
	}
	for s, day := range seasons {
		for _, p := range Places {
			loc, err := time.LoadLocation(p.Zone)
			if err != nil {
				panic(err)
			}
			noon := day.Add(12 * time.Hour)
			_, there := noon.In(loc).Zone()
			_, here := noon.In(east).Zone()
			o[s] = append(o[s], (there-here)/3600)
		}
	}
	return o
}

type Meeting struct {
	Name    string `json:"name"`
	Day     string `json:"day"`
	Hour    int    `json:"hour"`
	Minutes int    `json:"minutes"`
}

type Request struct {
	Today     map[string]int `json:"today"`
	Later     map[string]int `json:"later"`
	CoreStart int            `json:"coreStart"`
	CoreEnd   int            `json:"coreEnd"`
	DayStart  int            `json:"dayStart"`
	DayEnd    int            `json:"dayEnd"`
	MinPool   int            `json:"minPool"`
	Quarter   int            `json:"quarter"`
	Meetings  []Meeting      `json:"meetings"`
}

func Sample() Request {
	return Request{
		Today:     map[string]int{"east": 12, "central": 4, "mountain": 2, "arizona": 1, "pacific": 3, "alaska": 0, "hawaii": 1, "puertorico": 1, "guam": 0},
		Later:     map[string]int{"east": 28, "central": 11, "mountain": 6, "arizona": 3, "pacific": 11, "alaska": 1, "hawaii": 4, "puertorico": 5, "guam": 3},
		CoreStart: 11, CoreEnd: 15, DayStart: 8, DayEnd: 18, MinPool: 5, Quarter: 0,
		Meetings: []Meeting{
			{"Engineering leaders", "Monday", 10, 60},
			{"Design review", "Tuesday", 12, 60},
			{"All hands", "Thursday", 13, 45},
			{"Incident review", "Friday", 9, 45},
		},
	}
}

type FieldError struct {
	Field   string `json:"field"`
	Message string `json:"error"`
}

func (e *FieldError) Error() string { return e.Field + ": " + e.Message }

func bad(field, format string, a ...any) error {
	return &FieldError{field, fmt.Sprintf(format, a...)}
}

func (r Request) validate() error {
	for _, g := range []struct {
		name string
		m    map[string]int
	}{{"today", r.Today}, {"later", r.Later}} {
		total := 0
		for id, n := range g.m {
			if placeIndex(id) < 0 {
				return bad(g.name+"."+id, "unknown place")
			}
			if n < 0 || n > maxPeople {
				return bad(g.name+"."+id, "must be from 0 to %d", maxPeople)
			}
			total += n
		}
		if total == 0 {
			return bad(g.name, "needs at least one person")
		}
	}
	if r.CoreStart < 0 || r.CoreStart > 23 {
		return bad("coreStart", "must be an hour from 0 to 23")
	}
	if r.CoreEnd <= r.CoreStart || r.CoreEnd > 24 {
		return bad("coreEnd", "must be after the start and no later than 24")
	}
	if r.DayStart < 0 || r.DayStart > 23 {
		return bad("dayStart", "must be an hour from 0 to 23")
	}
	if r.DayEnd <= r.DayStart || r.DayEnd > 24 {
		return bad("dayEnd", "must be after the start and no later than 24")
	}
	if r.MinPool < 1 || r.MinPool > 20 {
		return bad("minPool", "must be from 1 to 20")
	}
	if r.Quarter < 0 || r.Quarter > 4 {
		return bad("quarter", "must be from 0 to 4")
	}
	if len(r.Meetings) > 12 {
		return bad("meetings", "at most 12")
	}
	for i, m := range r.Meetings {
		f := fmt.Sprintf("meetings.%d", i)
		if m.Hour < 0 || m.Hour > 23 {
			return bad(f+".hour", "must be an hour from 0 to 23")
		}
		if m.Minutes < 15 || m.Minutes > 240 {
			return bad(f+".minutes", "must be from 15 to 240")
		}
		if len(m.Name) > 60 || len(m.Day) > 12 {
			return bad(f+".name", "is too long")
		}
	}
	return nil
}

func placeIndex(id string) int {
	for i, p := range Places {
		if p.ID == id {
			return i
		}
	}
	return -1
}

// headcount gives the people per place after q of four quarters, hired at an even pace.
func headcount(r Request, q int) []int {
	n := make([]int, len(Places))
	for i, p := range Places {
		a, b := r.Today[p.ID], r.Later[p.ID]
		n[i] = a + int(math.Round(float64((b-a)*q)/4))
	}
	return n
}

func sum(n []int) (t int) {
	for _, v := range n {
		t += v
	}
	return t
}

func clock(h int) string {
	h = ((h % 24) + 24) % 24
	switch {
	case h == 0:
		return "12 AM"
	case h == 12:
		return "12 PM"
	case h < 12:
		return fmt.Sprintf("%d AM", h)
	}
	return fmt.Sprintf("%d PM", h-12)
}

func clockMin(minutes int) string {
	minutes = ((minutes % 1440) + 1440) % 1440
	h, m := minutes/60, minutes%60
	if m == 0 {
		return clock(h)
	}
	s := clock(h)
	i := strings.IndexByte(s, ' ')
	return fmt.Sprintf("%s:%02d%s", s[:i], m, s[i:])
}

// inside reports how many minutes of a block fall in the local working day.
func inside(startET, minutes, offset, dayStart, dayEnd int) int {
	from := ((startET+offset)%24 + 24) % 24 * 60
	in := 0
	for m := from; m < from+minutes; m += 15 {
		t := m % 1440
		if t >= dayStart*60 && t < dayEnd*60 {
			in += 15
		}
	}
	return in
}

type CoreRow struct {
	Place  string `json:"place"`
	People int    `json:"people"`
	Winter string `json:"winter"`
	Summer string `json:"summer"`
	// Missing is the hours of the block outside the local day, in the worse season.
	Missing float64 `json:"missing"`
}

type Block struct {
	Start  int     `json:"start"`
	End    int     `json:"end"`
	Inside int     `json:"inside"`
	Total  int     `json:"total"`
	Share  float64 `json:"share"`
}

// score counts the people whose whole block is inside their day in both seasons, and the person-minutes inside.
func score(r Request, n []int, start, length int) (full, minutes int) {
	for i := range Places {
		worst := length * 60
		for s := range seasons {
			in := inside(start, length*60, offsets[s][i], r.DayStart, r.DayEnd)
			worst = min(worst, in)
			minutes += in * n[i]
		}
		if worst == length*60 {
			full += n[i]
		}
	}
	return full, minutes
}

func block(r Request, n []int, start, length int) Block {
	full, _ := score(r, n, start, length)
	t := sum(n)
	return Block{Start: start, End: start + length, Inside: full, Total: t, Share: float64(full) / float64(t)}
}

func coreHours(r Request, n []int) ([]CoreRow, Block, Block) {
	length := r.CoreEnd - r.CoreStart
	var rows []CoreRow
	for i, p := range Places {
		row := CoreRow{Place: p.Name, People: n[i]}
		var text [2]string
		for s := range seasons {
			o := offsets[s][i]
			text[s] = clock(r.CoreStart+o) + " to " + clock(r.CoreEnd+o)
			miss := float64(length*60-inside(r.CoreStart, length*60, o, r.DayStart, r.DayEnd)) / 60
			row.Missing = math.Max(row.Missing, miss)
		}
		row.Winter, row.Summer = text[0], text[1]
		rows = append(rows, row)
	}
	bestStart, bestFull, bestMin := r.CoreStart, -1, -1
	for start := 0; start+length <= 24; start++ {
		full, minutes := score(r, n, start, length)
		if full > bestFull || (full == bestFull && minutes > bestMin) {
			bestStart, bestFull, bestMin = start, full, minutes
		}
	}
	return rows, block(r, n, r.CoreStart, length), block(r, n, bestStart, length)
}

type MeetingRow struct {
	Meeting
	Outside int      `json:"outside"`
	Total   int      `json:"total"`
	Who     []string `json:"who"`
}

func meetings(r Request, n []int) []MeetingRow {
	var out []MeetingRow
	for _, m := range r.Meetings {
		row := MeetingRow{Meeting: m, Total: sum(n), Who: []string{}}
		for i, p := range Places {
			if n[i] == 0 {
				continue
			}
			for s := range seasons {
				if inside(m.Hour, m.Minutes, offsets[s][i], r.DayStart, r.DayEnd) < m.Minutes {
					row.Outside += n[i]
					local := (m.Hour + offsets[s][i]) * 60
					row.Who = append(row.Who, fmt.Sprintf("%s (%s to %s)", p.Name, clockMin(local), clockMin(local+m.Minutes)))
					break
				}
			}
		}
		out = append(out, row)
	}
	return out
}

func isNight(localHour int) bool {
	h := ((localHour % 24) + 24) % 24
	return h >= nightFrom || h < nightTo
}

// nights[place][start][length] is the night hours a day, averaged over both seasons, of a shift starting at that Eastern hour.
var nights = loadNights()

func loadNights() [][24][25]float64 {
	out := make([][24][25]float64, len(Places))
	for i := range Places {
		for start := 0; start < 24; start++ {
			total := 0.0
			for l := 1; l <= 24; l++ {
				for s := range seasons {
					if isNight(start + l - 1 + offsets[s][i]) {
						total += 0.5
					}
				}
				out[i][start][l] = total
			}
		}
	}
	return out
}

type Shift struct {
	From   int      `json:"from"`
	To     int      `json:"to"`
	Places []string `json:"places"`
	People int      `json:"people"`
	// NightHours is per person per quarter, for the place in this pool that gets the most.
	NightHours float64 `json:"nightHours"`
	Weeks      float64 `json:"weeks"`
}

type Design struct {
	Shifts   int     `json:"shifts"`
	Possible bool    `json:"possible"`
	Why      string  `json:"why,omitempty"`
	Worst    float64 `json:"worst"`
	Average  float64 `json:"average"`
	Weeks    float64 `json:"weeks"`
	Plan     []Shift `json:"plan"`
}

const daysPerQuarter = 13 * 7

// design finds the handoff hours and the places per shift that give the unluckiest person the fewest night hours on call.
// A place is never split between two shifts.
func design(n []int, k, minPool int) Design {
	d := Design{Shifts: k, Plan: []Shift{}}
	var used []int
	for i, v := range n {
		if v > 0 {
			used = append(used, i)
		}
	}
	total := sum(n)
	if total < k*minPool {
		d.Why = fmt.Sprintf("needs %d people, the team has %d", k*minPool, total)
		return d
	}
	var starts [][]int
	var pick func(from int, got []int)
	pick = func(from int, got []int) {
		if len(got) == k {
			if k > 1 {
				for j := range got {
					l := (got[(j+1)%k] - got[j] + 24) % 24
					if l < 6 || l > 14 {
						return
					}
				}
			}
			starts = append(starts, append([]int(nil), got...))
			return
		}
		for h := from; h < 24; h++ {
			pick(h+1, append(got, h))
		}
	}
	if k == 1 {
		starts = [][]int{{9}}
	} else {
		pick(0, nil)
	}
	bestWorst, bestSum := math.Inf(1), math.Inf(1)
	var bestStarts []int
	bestAssign, assign := make([]int, len(used)), make([]int, len(used))
	rest := make([]int, len(used)+1)
	for u := len(used) - 1; u >= 0; u-- {
		rest[u] = rest[u+1] + n[used[u]]
	}
	for _, st := range starts {
		length := func(j int) int {
			if k == 1 {
				return 24
			}
			return (st[(j+1)%k] - st[j] + 24) % 24
		}
		var night [3][16]float64
		for j := 0; j < k; j++ {
			for u, i := range used {
				night[j][u] = nights[i][st[j]][length(j)]
			}
		}
		var size [3]int
		var heaviest [3]float64
		var place func(u int)
		place = func(u int) {
			// Cut a branch once the people left cannot bring every shift up to the size it needs.
			short := 0
			for j := 0; j < k; j++ {
				need := minPool
				if !math.IsInf(bestWorst, 1) {
					need = max(need, int(math.Ceil(heaviest[j]*daysPerQuarter/(bestWorst+1e-9))))
				}
				short += max(0, need-size[j])
			}
			if short > rest[u] {
				return
			}
			if u < len(used) {
				for j := 0; j < k; j++ {
					was := heaviest[j]
					assign[u], size[j], heaviest[j] = j, size[j]+n[used[u]], math.Max(was, night[j][u])
					place(u + 1)
					size[j], heaviest[j] = size[j]-n[used[u]], was
				}
				return
			}
			worst, all := 0.0, 0.0
			for v, i := range used {
				j := assign[v]
				per := night[j][v] * daysPerQuarter / float64(size[j])
				worst = math.Max(worst, per)
				all += per * float64(n[i])
			}
			if worst < bestWorst-1e-9 || (worst < bestWorst+1e-9 && all < bestSum-1e-9) {
				bestWorst, bestSum, bestStarts = worst, all, st
				copy(bestAssign, assign)
			}
		}
		place(0)
	}
	if bestStarts == nil {
		d.Why = fmt.Sprintf("no split of whole places gives every shift %d people", minPool)
		return d
	}
	d.Possible = true
	d.Worst = round(bestWorst)
	d.Average = round(bestSum / float64(total))
	for j := 0; j < k; j++ {
		s := Shift{From: bestStarts[j], To: (bestStarts[(j+1)%k]) % 24, Places: []string{}}
		l := 24
		if k > 1 {
			l = (s.To - s.From + 24) % 24
		}
		for u, i := range used {
			if bestAssign[u] == j {
				s.People += n[i]
				s.Places = append(s.Places, Places[i].Name)
			}
		}
		for u, i := range used {
			if bestAssign[u] == j {
				s.NightHours = math.Max(s.NightHours, round(nights[i][s.From][l]*daysPerQuarter/float64(s.People)))
			}
		}
		s.Weeks = round(13 / float64(s.People))
		d.Weeks = math.Max(d.Weeks, s.Weeks)
		d.Plan = append(d.Plan, s)
	}
	return d
}

var (
	cacheMu sync.Mutex
	cache   = map[string]Design{}
)

// The search takes most of a request and depends only on the headcount, so a repeat costs nothing.
func cachedDesign(n []int, k, minPool int) Design {
	key := fmt.Sprint(n, k, minPool)
	cacheMu.Lock()
	d, ok := cache[key]
	cacheMu.Unlock()
	if ok {
		return d
	}
	d = design(n, k, minPool)
	cacheMu.Lock()
	if len(cache) >= 2000 {
		clear(cache)
	}
	cache[key] = d
	cacheMu.Unlock()
	return d
}

func round(v float64) float64 { return math.Round(v*10) / 10 }

type Quarter struct {
	Quarter int      `json:"quarter"`
	People  int      `json:"people"`
	Designs []Design `json:"designs"`
	Best    int      `json:"best"`
}

func quarters(r Request) []Quarter {
	var out []Quarter
	for q := 0; q <= 4; q++ {
		n := headcount(r, q)
		row := Quarter{Quarter: q, People: sum(n)}
		worst := math.Inf(1)
		for k := 1; k <= 3; k++ {
			d := cachedDesign(n, k, r.MinPool)
			row.Designs = append(row.Designs, d)
			if d.Possible && d.Worst < worst {
				row.Best, worst = k, d.Worst
			}
		}
		out = append(out, row)
	}
	return out
}

type Result struct {
	Quarter   int          `json:"quarter"`
	People    int          `json:"people"`
	Core      []CoreRow    `json:"core"`
	Chosen    Block        `json:"chosen"`
	Best      Block        `json:"best"`
	Meetings  []MeetingRow `json:"meetings"`
	Quarters  []Quarter    `json:"quarters"`
	Agreement string       `json:"agreement"`
}

func Run(r Request) (Result, error) {
	if err := r.validate(); err != nil {
		return Result{}, err
	}
	n := headcount(r, r.Quarter)
	if sum(n) == 0 {
		return Result{}, bad("today", "needs at least one person")
	}
	res := Result{Quarter: r.Quarter, People: sum(n)}
	res.Core, res.Chosen, res.Best = coreHours(r, n)
	res.Meetings = meetings(r, n)
	res.Quarters = quarters(r)
	res.Agreement = agreement(r, res)
	return res, nil
}

func QuarterName(q int) string {
	if q == 0 {
		return "Today"
	}
	return fmt.Sprintf("After quarter %d", q)
}

func agreement(r Request, res Result) string {
	var b strings.Builder
	w := func(format string, a ...any) { fmt.Fprintf(&b, format+"\n", a...) }
	w("HOW WE WORK ACROSS TIME ZONES")
	w("%s: %d engineers. Sample draft from made-up numbers.", QuarterName(r.Quarter), res.People)
	w("")
	w("1. Writing comes first. Decisions are written down where everyone can read them. Nobody has to be awake for a decision to count.")
	w("2. Core hours are %s to %s Eastern. In them, answer the same day; outside them, answer by the next working day.", clock(r.CoreStart), clock(r.CoreEnd))
	for _, c := range res.Core {
		if c.People == 0 {
			continue
		}
		line := "   " + c.Place + ": " + c.Winter + " (January), " + c.Summer + " (July)"
		if c.Missing > 0 {
			line += fmt.Sprintf(" - %g h outside the working day; not expected to attend that part", c.Missing)
		}
		w("%s", line)
	}
	w("3. Clocks change on March 14 and November 7, 2027. Arizona, Hawaii, Puerto Rico and Guam do not change, so their local hours move by one.")
	w("4. Standing meetings (Eastern time):")
	for _, m := range res.Meetings {
		line := fmt.Sprintf("   %s %s, %s, %d min", m.Day, clock(m.Hour), m.Name, m.Minutes)
		if m.Outside > 0 {
			line += fmt.Sprintf(" - outside the day for %d of %d: record it and post notes", m.Outside, m.Total)
		}
		w("%s", line)
	}
	q := res.Quarters[r.Quarter]
	if q.Best == 0 {
		w("5. On call: the team is too small for a rota with at least %d people in it. Hire or borrow before promising round-the-clock cover.", r.MinPool)
		return b.String()
	}
	d := q.Designs[q.Best-1]
	if d.Shifts == 1 {
		w("5. On call: one weekly rota, around the clock, everyone in it. About %g weeks per person per quarter and %g night hours on call.", d.Weeks, d.Worst)
	} else {
		w("5. On call: %d shifts a day that hand over between places, one week at a time.", d.Shifts)
		for _, s := range d.Plan {
			w("   %s to %s Eastern: %s (%d people, %g weeks and up to %g night hours per person per quarter)", clock(s.From), clock(s.To), strings.Join(s.Places, ", "), s.People, s.Weeks, s.NightHours)
		}
	}
	w("   Night means 10 PM to 7 AM where the person lives. A night page is followed by a later start.")
	return b.String()
}
