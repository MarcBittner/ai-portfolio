package shaping

import (
	"errors"
	"fmt"
	"math"
	"sort"
	"strings"

	"inappqps/rtb"
)

type Result struct {
	Minutes  int            `json:"minutes"`
	Policies []PolicyResult `json:"policies"`
	Buyers   []BuyerResult  `json:"buyers"`
	Gate     []CodeCount    `json:"gate"`
	Held     float64        `json:"held"` // share of requests the gate holds
	Decided  int            `json:"decided"`
}

type PolicyResult struct {
	Name    string        `json:"name"`
	Revenue []float64     `json:"revenue"`
	Sent    [buyers][]int `json:"-"`
}

type CodeCount struct {
	Code  string  `json:"code"`
	Share float64 `json:"share"`
}

type BuyerResult struct {
	Name      string      `json:"name"`
	Buys      string      `json:"buys"`
	Cap       int         `json:"cap"`
	Offered   float64     `json:"offered"` // eligible requests a second
	Cut       float64     `json:"cut"`     // dollars per 1,000 requests at the edge of the cap
	Rows      []Row       `json:"rows"`
	Diagnosis []Diagnosis `json:"diagnosis"`
}

// Row is one segment over the last ten minutes, all countries together.
type Row struct {
	ID      ID      `json:"id"`
	Format  Format  `json:"format"`
	Label   string  `json:"label"`
	Offered float64 `json:"offered"`
	Learner float64 `json:"learner"` // requests a second sent by the bid-rate learner
	Aware   float64 `json:"aware"`   // requests a second sent by the signal-aware shaper
	BidRate float64 `json:"bidRate"` // -1 when fewer than ten requests were sent
	Value   float64 `json:"value"`   // expected dollars per 1,000 requests
	Missing float64 `json:"missing"` // share of requests without the signal the buyer needs
	Reason  string  `json:"reason"`
}

type Cause string

const (
	CauseSignal Cause = "signal"
	CauseDemand Cause = "demand"
	CauseBlind  Cause = "blind"
)

type Diagnosis struct {
	ID     ID      `json:"id"`
	Format Format  `json:"format"`
	Label  string  `json:"label"`
	Cause  Cause   `json:"cause"`
	Before float64 `json:"before"` // bid rate before the incident
	With   float64 `json:"with"`   // bid rate now on requests that have the signal, -1 without evidence
	Lacks  float64 `json:"lacks"`  // bid rate now on requests that lack it, -1 without evidence
	SentOK int32   `json:"sentOk"`
	Weight float64 `json:"weight"` // dollars an hour the segment earned before
	Text   string  `json:"text"`
}

func label(i ID, f Format) string { return FormatNames[f] + ", " + IDNames[i] }

func (c *Count) add(x Count) {
	c.Offered, c.Sent, c.Bids, c.Wins, c.Revenue = c.Offered+x.Offered, c.Sent+x.Sent, c.Bids+x.Bids, c.Wins+x.Wins, c.Revenue+x.Revenue
}

func (c Count) rate(atLeast int32) float64 {
	if c.Sent < atLeast || c.Sent == 0 {
		return -1
	}
	return float64(c.Bids) / float64(c.Sent)
}

// sum adds up minutes [from, to) of one buyer, ID state and format over all countries. half is 0 for
// requests with the buyer's signal and 1 for requests without it.
func (s *state) sum(b int, i ID, f Format, half, from, to int) (c Count) {
	for m := max(from, 0); m < min(to, len(s.log)); m++ {
		for g := range geos {
			c.add(s.log[m][b][segment(i, f, g)+half*segments])
		}
	}
	return c
}

// Run is a replayed hour with the plans that are in force at its last minute.
type Run struct {
	Params Params
	Result Result
	states []*state
}

func Replay(p Params) Result { return NewRun(p).Result }

func NewRun(p Params) *Run {
	p = p.Safe()
	st := simulate(p, 1, []policy{
		{name: "Even throttle"},
		{name: "Bid-rate learner", learns: true, retest: p.Retest},
		{name: "Signal-aware shaper", learns: true, signal: true, retest: p.Retest},
	})
	res := Result{Minutes: p.Now, Decided: (p.Now + warmup) * PerMinute}
	for _, s := range st {
		pr := PolicyResult{Name: s.name, Revenue: s.revenue}
		for b := range buyers {
			for m := range s.log {
				n := 0
				for k := range keys {
					n += int(s.log[m][b][k].Sent)
				}
				pr.Sent[b] = append(pr.Sent[b], n)
			}
		}
		res.Policies = append(res.Policies, pr)
	}
	for b := range buyers {
		res.Buyers = append(res.Buyers, buyerResult(b, p, st))
	}
	res.Gate, res.Held = gateCounts(ramp(p.Incident, "sdk", p.Now-1))
	return &Run{p, res, st}
}

// Decision is what the signal-aware shaper would do now with one request for one buyer.
type Decision struct {
	Buyer   string  `json:"buyer"`
	Refused string  `json:"refused"` // why the buyer may not get it, or ""
	Chance  float64 `json:"chance"`
	Value   float64 `json:"value"` // dollars per 1,000 requests like this one
	Cut     float64 `json:"cut"`
	Missing bool    `json:"missing"`
	Known   bool    `json:"known"` // the replay has traffic like this
	Guess   bool    `json:"guess"` // too few were sent to know: the value leans on the buyer's average
}

// Decide places a checked request into its segment and reads the plan of the moment.
func (r *Run) Decide(v rtb.Verdict, s *rtb.Supply) (string, []Decision) {
	id, f, g, ok := Classify(v.Request, s)
	name := label(id, f)
	if ok {
		name += ", " + GeoNames[g]
	}
	var out []Decision
	st := r.states[Aware]
	for b := range buyers {
		d := Decision{Buyer: Buyers[b].Name, Known: ok, Refused: Buyers[b].Refuse(v.Request, v.Consent, v.GDPR, f),
			Missing: Buyers[b].MissingSignal(v.Request, &v.Request.Imp[0]), Cut: st.cut[b] * 1000}
		if v.Hold {
			d.Refused = "The gate holds this request for every buyer."
		}
		if d.Refused == "" && ok {
			k := segment(id, f, g)
			if d.Missing {
				k += segments
			}
			d.Chance, d.Value = min(1, st.chance[b][k]), st.est[b][k].value(st.average(b))*1000
			d.Guess = st.est[b][k].sent < enough
		}
		out = append(out, d)
	}
	return name, out
}

func buyerResult(b int, p Params, st []*state) BuyerResult {
	aware, learner := st[Aware], st[Learner]
	r := BuyerResult{Name: Buyers[b].Name, Buys: Buyers[b].Buys, Cap: p.Caps[b], Cut: aware.cut[b] * 1000, Diagnosis: []Diagnosis{}}
	from := max(0, p.Now-10)
	seconds := float64(p.Now-from) * 60
	for i := range ids {
		for f := range formats {
			ok, bad := aware.sum(b, i, f, 0, from, p.Now), aware.sum(b, i, f, 1, from, p.Now)
			all := ok
			all.add(bad)
			if all.Offered == 0 {
				continue
			}
			row := Row{ID: i, Format: f, Label: label(i, f), Offered: float64(all.Offered) / seconds, Aware: float64(all.Sent) / seconds,
				Learner: float64(learner.sum(b, i, f, 0, from, p.Now).Sent) / seconds, BidRate: all.rate(10), Missing: float64(bad.Offered) / float64(all.Offered)}
			row.Value = aware.groupValue(b, i, f) * 1000
			share := row.Aware / row.Offered
			switch {
			case row.Missing >= .5:
				row.Reason = "SKAN data missing"
			case p.Caps[b]*Hour >= int(aware.offered(b)):
				row.Reason = "The cap is not reached"
			case share <= p.Retest+.01 && p.Retest > 0:
				row.Reason = "Retests only"
			case share < .005:
				row.Reason = "Below the cut"
			default:
				row.Reason = aware.above(b, i, f)
			}
			if d, found := diagnose(aware, b, i, f, p.Now); found {
				r.Diagnosis = append(r.Diagnosis, d)
				row.Reason = map[Cause]string{CauseSignal: "SKAN data missing", CauseDemand: "Buyer bids less", CauseBlind: "Not tested since the drop"}[d.Cause]
			}
			r.Offered += row.Offered
			r.Rows = append(r.Rows, row)
		}
	}
	sort.SliceStable(r.Rows, func(a, c int) bool { return r.Rows[a].Value > r.Rows[c].Value })
	sort.SliceStable(r.Diagnosis, func(a, c int) bool { return r.Diagnosis[a].Weight > r.Diagnosis[c].Weight })
	return r
}

// offered is the number of requests expected in the next minute.
func (s *state) offered(b int) (n float64) {
	for _, v := range s.volume[b] {
		n += v
	}
	return n
}

// above names the countries whose requests all fit under the cap in the next minute.
func (s *state) above(b int, i ID, f Format) string {
	var names []string
	for g := range geos {
		if k := segment(i, f, g); s.volume[b][k] > 0 && s.chance[b][k] > .99 {
			names = append(names, GeoNames[g])
		}
	}
	switch len(names) {
	case 0:
		return "At the edge of the cap"
	case int(geos):
		return "Above the cut everywhere"
	}
	return "Above the cut in " + strings.Join(names, ", ")
}

// groupValue is the expected revenue of one request, weighted by what is offered now.
func (s *state) groupValue(b int, i ID, f Format) float64 {
	all := s.average(b)
	sum, vol := 0.0, 0.0
	for g := range geos {
		for half := range 2 {
			k := segment(i, f, g) + half*segments
			sum, vol = sum+s.est[b][k].value(all)*s.volume[b][k], vol+s.volume[b][k]
		}
	}
	return sum / max(vol, 1e-9)
}

// diagnose compares a segment with its own first minutes, using only what the exchange has logged.
func diagnose(s *state, b int, i ID, f Format, now int) (Diagnosis, bool) {
	if now <= Start {
		return Diagnosis{}, false
	}
	const baseline = 5
	before := s.sum(b, i, f, 0, baseline, Start)
	from := max(now-10, Start+4)
	with, lacks := s.sum(b, i, f, 0, from, now), s.sum(b, i, f, 1, from, now)
	// A shaper that dropped the faulty requests has no fresh evidence on them, but it has seen them fail.
	seen := s.sum(b, i, f, 1, Start, now)
	if before.Sent < 200 || before.Bids < 20 {
		return Diagnosis{}, false
	}
	d := Diagnosis{ID: i, Format: f, Label: label(i, f), Before: before.rate(1), With: with.rate(40), Lacks: seen.rate(20), SentOK: with.Sent,
		Weight: before.Revenue * 60 / float64(Start-baseline)}
	missing := float64(lacks.Offered) / math.Max(1, float64(lacks.Offered+with.Offered))
	switch {
	case missing >= .3 && d.Lacks >= 0 && d.Lacks < d.Before/2:
		d.Cause = CauseSignal
		d.Text = fmt.Sprintf("%.0f%% of these requests now lack the SKAdNetwork data this buyer needs. Without it %s of them get a bid. Before, with it, %s did.", missing*100, pct(d.Lacks), pct(d.Before))
	case d.With >= 0 && d.With < d.Before/2 && tooFar(before.evidence(), with.evidence()):
		d.Cause = CauseDemand
		d.Text = fmt.Sprintf("The requests are complete, and still the bid rate fell from %s to %s. The buyer changed something, not our traffic.", pct(d.Before), pct(d.With))
	default:
		where, offered, sent := s.blind(b, i, f, from, now)
		if where == "" {
			return Diagnosis{}, false
		}
		d.Cause = CauseBlind
		d.Text = fmt.Sprintf("The requests were complete when bids stopped, so it was not our SDK. Sending stopped too: in %s only %d of the last %d requests went out. Nobody can tell whether the buyer wants them again.", where, sent, offered)
	}
	return d, true
}

// blind names the countries where the last known bid rate had collapsed and almost nothing has been
// sent since. It compares country by country, because each one has an estimate of its own.
func (s *state) blind(b int, i ID, f Format, from, now int) (where string, offered, sent int32) {
	var names []string
	for g := range geos {
		var before, last Count
		for m := range s.log {
			c := s.log[m][b][segment(i, f, g)]
			if m >= 5 && m < Start {
				before.add(c)
			}
			if m >= from && m < now {
				last.add(c)
			}
		}
		e := s.est[b][segment(i, f, g)]
		if before.Sent >= 100 && last.Offered > 100 && last.Sent < 20 && e.bids/max(e.sent, 1) < before.rate(1)/2 {
			names, offered, sent = append(names, GeoNames[g]), offered+last.Offered, sent+last.Sent
		}
	}
	return strings.Join(names, " and "), offered, sent
}

func pct(v float64) string { return fmt.Sprintf("%.0f%%", v*100) }

func (c Count) evidence() evidence { return evidence{float64(c.Sent), float64(c.Bids), c.Revenue} }

// tooFar is a two-proportion z test on the bid rate at four standard errors: with a hundred segments judged every minute, three would raise false alarms.
func tooFar(a, b evidence) bool {
	p := (a.bids + b.bids) / (a.sent + b.sent)
	se := math.Sqrt(p * (1 - p) * (1/a.sent + 1/b.sent))
	return se > 0 && math.Abs(a.bids/a.sent-b.bids/b.sent)/se > 4
}

func gateCounts(faulty float64) ([]CodeCount, float64) {
	pools := traffic()
	count, held := map[string]float64{}, 0.0
	for kind, w := range []float64{1 - faulty, faulty} {
		for i := range pools[kind] {
			t := &pools[kind][i]
			for _, c := range t.codes {
				count[c] += w / pool
			}
			if t.hold {
				held += w / pool
			}
		}
	}
	out := []CodeCount{}
	for _, c := range sortedKeys(count) {
		if count[c] > 0 {
			out = append(out, CodeCount{c, count[c]})
		}
	}
	sort.SliceStable(out, func(a, b int) bool { return out[a].Share > out[b].Share })
	return out, held
}

// Shares are the retest shares the advice compares.
var Shares = []float64{0, .01, .02, .05, .1, .2}

var Incidents = []string{"none", "sdk", "pause"}

type Advice struct {
	Shares  []float64   `json:"shares"`
	Revenue [][]float64 `json:"revenue"` // by share, then by incident, dollars over the hour
	Best    int         `json:"best"`
}

// AdviceColumn replays the full hour of one incident once for each retest share, on the same traffic.
func AdviceColumn(caps [buyers]int, incident string, draw int) []float64 {
	var ps []policy
	for _, x := range Shares {
		ps = append(ps, policy{learns: true, signal: true, retest: x})
	}
	var out []float64
	for _, s := range simulate(Params{Caps: caps, Incident: incident, Now: Hour}.Safe(), uint64(draw)+1, ps) {
		sum := 0.0
		for _, v := range s.revenue {
			sum += v
		}
		out = append(out, sum)
	}
	return out
}

// Compare averages the draws and picks the share whose worst loss over the incidents is smallest.
// columns holds, for each incident and each draw, one AdviceColumn.
func Compare(columns [][][]float64) (Advice, error) {
	a := Advice{Shares: Shares, Revenue: make([][]float64, len(Shares))}
	if len(columns) != len(Incidents) {
		return a, errors.New("The comparison needs one column per incident.")
	}
	for i := range a.Revenue {
		a.Revenue[i] = make([]float64, len(columns))
	}
	for c, draws := range columns {
		for _, column := range draws {
			if len(column) != len(Shares) {
				return a, errors.New("The comparison needs one value per retest share.")
			}
			for i, v := range column {
				a.Revenue[i][c] += v / float64(len(draws))
			}
		}
	}
	a.Best = smallestWorstLoss(a.Revenue)
	return a, nil
}

func smallestWorstLoss(revenue [][]float64) int {
	best, bestLoss := 0, math.Inf(1)
	for i, row := range revenue {
		worst := 0.0
		for c := range row {
			top := math.Inf(-1)
			for _, other := range revenue {
				top = max(top, other[c])
			}
			worst = max(worst, top-row[c])
		}
		if worst < bestLoss {
			best, bestLoss = i, worst
		}
	}
	return best
}
