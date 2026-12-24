package shaping

import (
	"math"
	"math/rand/v2"
)

const (
	Offered   = 240 // requests a second
	PerMinute = Offered * 60
	Hour      = 60
	Start     = 20 // minute the incident begins
	End       = 40 // minute it is over
	warmup    = 20 // minutes of even throttling to learn from before the hour begins
)

type Params struct {
	Caps     [buyers]int `json:"caps"`
	Retest   float64     `json:"retest"`
	Incident string      `json:"incident"` // none, sdk or pause
	Now      int         `json:"now"`      // minutes of the hour that have passed
}

// Safe brings every setting into the range the replay can run.
func (p Params) Safe() Params {
	for i := range p.Caps {
		p.Caps[i] = min(max(p.Caps[i], 1), Offered)
	}
	if !(p.Retest >= 0) {
		p.Retest = 0
	}
	p.Retest = min(p.Retest, .5)
	p.Now = min(max(p.Now, 1), Hour)
	return p
}

// Order of the policies in a result.
const (
	Even = iota
	Learner
	Aware
)

type policy struct {
	name   string
	learns bool
	signal bool // keep a separate estimate for requests that lack a signal the buyer needs
	retest float64
}

// evidence is what came back for the requests sent.
type evidence struct{ sent, bids, revenue float64 }

// estimate is what one policy knows about one buyer and segment. Evidence fades only when new
// evidence comes in, so a segment that gets no requests keeps its last value.
type estimate struct {
	evidence
	fresh evidence // not judged yet
}

const (
	memory = 400 // sends after which old evidence counts half
	enough = 40  // sends needed to judge whether a buyer has changed
)

// learn adds fresh evidence. When its bid rate is too far from the known one, the buyer or the
// request has changed, and the old evidence is dropped instead of fading out slowly.
func (e *estimate) learn(c Count) {
	f := &e.fresh
	f.sent, f.bids, f.revenue = f.sent+float64(c.Sent), f.bids+float64(c.Bids), f.revenue+c.Revenue
	if f.sent < enough {
		return
	}
	keep := math.Exp2(-f.sent / memory)
	if e.sent > 0 && tooFar(e.evidence, *f) {
		keep = 0
	}
	e.evidence = evidence{e.sent*keep + f.sent, e.bids*keep + f.bids, e.revenue*keep + f.revenue}
	*f = evidence{}
}

// value is the expected revenue of one request sent: bid chance times revenue per bid, each pulled
// towards the buyer's average while there is little evidence.
func (e *estimate) value(all evidence) float64 {
	if all.sent == 0 || all.bids == 0 {
		return 0
	}
	const few = 10
	bid := (e.bids + few*all.bids/all.sent) / (e.sent + few)
	perBid := (e.revenue + few*all.revenue/all.bids) / (e.bids + few)
	return bid * perBid
}

// Count is one minute of one segment as the exchange logs it.
type Count struct {
	Offered, Sent, Bids, Wins int32
	Revenue                   float64
}

type minuteLog [buyers][keys]Count

type state struct {
	policy
	est     [buyers][keys]estimate
	volume  [buyers][keys]float64
	chance  [buyers][keys]float64
	cut     [buyers]float64
	fallen  [buyers][keys]bool // was sent in full once, and is worth less than the cut now
	sold    [buyers][keys]bool
	log     []minuteLog
	revenue []float64
}

// average is all evidence about one buyer.
func (s *state) average(b int) (all evidence) {
	for k := range s.est[b] {
		e := &s.est[b][k]
		all.sent, all.bids, all.revenue = all.sent+e.sent, all.bids+e.bids, all.revenue+e.revenue
	}
	return all
}

func (s *state) plan(caps [buyers]int) {
	for b := range buyers {
		if !s.learns {
			total := 0.0
			for _, v := range s.volume[b] {
				total += v
			}
			for k := range s.chance[b] {
				s.chance[b][k] = min(1, float64(caps[b]*60)/max(total, 1))
			}
			continue
		}
		all := s.average(b)
		var value [keys]float64
		for k := range value {
			value[k] = s.est[b][k].value(all)
		}
		p, cut := Allocate(value[:], s.volume[b][:], s.fallen[b][:], float64(caps[b]*60), s.retest)
		copy(s.chance[b][:], p)
		s.cut[b] = cut
		for k, v := range value {
			s.sold[b][k] = s.sold[b][k] || v > cut*1.2
			s.fallen[b][k] = s.sold[b][k] && v < cut
		}
	}
}

func (s *state) key(t *template, b int) int {
	if s.signal && t.missing>>b&1 == 1 {
		return t.seg + segments
	}
	return t.seg
}

// ramp is the share of phones that run the faulty config, or see the paused buyer, in a minute.
func ramp(incident, want string, minute int) float64 {
	if incident != want || minute < Start || minute >= End+3 {
		return 0
	}
	if minute >= End {
		return []float64{.6, .3, .1}[minute-End]
	}
	return []float64{.3, .6, .9, 1}[min(minute-Start, 3)]
}

func simulate(p Params, seed uint64, policies []policy) []*state {
	pools, noise := traffic(), priceNoise()
	states := make([]*state, len(policies))
	for i := range policies {
		states[i] = &state{policy: policies[i]}
	}
	r := rand.New(rand.NewPCG(212, seed))
	type offer struct {
		b     int
		price float64
	}
	warm := policy{}
	for minute := -warmup; minute < p.Now; minute++ {
		logs := make([]minuteLog, len(states))
		sent := make([][buyers]int, len(states))
		revenue := make([]float64, len(states))
		for i, s := range states {
			if minute < 0 {
				s.policy = warm
			} else {
				s.policy = policies[i]
			}
			if minute > -warmup {
				s.plan(p.Caps)
			} else {
				for b := range s.chance {
					for k := range s.chance[b] {
						s.chance[b][k] = .2
					}
				}
			}
			s.signal = policies[i].signal
		}
		faulty, paused := ramp(p.Incident, "sdk", minute), 0.0
		if p.Incident == "pause" && minute >= Start && minute < End {
			paused = 1
		}
		for n := range PerMinute {
			slot := n*6/PerMinute + 1
			kind := 0
			if r.Float64() < faulty {
				kind = 1
			}
			t := &pools[kind][r.IntN(pool)]
			// Every draw is made for every request, so that all policies meet the same market.
			var draw, bidDraw [buyers]float64
			bits := r.Uint64()
			other := noise[bits&4095]
			var factor [buyers]float64
			for b := range buyers {
				draw[b], bidDraw[b] = r.Float64(), r.Float64()
				factor[b] = noise[bits>>(12*(b+1))&4095]
			}
			if t.hold {
				continue
			}
			id, f, g := ID(t.seg/int(formats)/int(geos)), Format(t.seg/int(geos)%int(formats)), Geo(t.seg%int(geos))
			var offers [buyers]offer
			for b := range buyers {
				if t.eligible>>b&1 == 0 {
					continue
				}
				c := bidChance[b][id] * bidFormat[b][f] * bidGeo[b][g]
				if t.missing>>b&1 == 1 {
					c *= withoutSignal
				}
				if b == 0 && id == IOSNoID && paused == 1 {
					c *= withoutSignal
				}
				if bidDraw[b] < c {
					offers[b] = offer{b, price[b][f] * priceGeo[g] * factor[b]}
				}
			}
			best := outside[f] * priceGeo[g] * other
			for i, s := range states {
				winner, top := -1, best
				for b := range buyers {
					if t.eligible>>b&1 == 0 {
						continue
					}
					k := s.key(t, b)
					c := &logs[i][b][k]
					c.Offered++
					if draw[b] >= s.chance[b][k] || sent[i][b] >= p.Caps[b]*10*slot {
						continue
					}
					sent[i][b]++
					c.Sent++
					if offers[b].price > 0 {
						c.Bids++
						if offers[b].price > top {
							winner, top = b, offers[b].price
						}
					}
				}
				if winner >= 0 {
					c := &logs[i][winner][s.key(t, winner)]
					c.Wins++
					c.Revenue += top / 1000
					revenue[i] += top / 1000
				}
			}
		}
		for i, s := range states {
			for b := range buyers {
				for k := range keys {
					c := logs[i][b][k]
					s.est[b][k].learn(c)
					if minute == -warmup {
						s.volume[b][k] = float64(c.Offered)
					} else {
						s.volume[b][k] = (s.volume[b][k] + float64(c.Offered)) / 2
					}
				}
			}
			if minute >= 0 {
				s.log = append(s.log, logs[i])
				s.revenue = append(s.revenue, revenue[i])
			}
		}
	}
	for i, s := range states {
		s.policy = policies[i]
		s.plan(p.Caps) // the plan for the next minute, which the screen shows as "now"
	}
	return states
}
