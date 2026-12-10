// Package rates holds a columnar set of synthetic negotiated rates and answers payer comparisons over it.
package rates

import (
	"math"
	"math/rand"
	"sort"
)

type Code struct {
	Code string  `json:"code"`
	Type string  `json:"type"`
	Name string  `json:"name"`
	Base float64 `json:"-"`
}

var Codes = []Code{
	{"99213", "CPT", "Office visit, established patient, level 3", 110},
	{"99285", "CPT", "Emergency department visit, level 5", 940},
	{"73721", "CPT", "MRI of knee joint without contrast", 620},
	{"70450", "CPT", "CT head without contrast", 430},
	{"45378", "CPT", "Colonoscopy, diagnostic", 1150},
	{"80053", "CPT", "Comprehensive metabolic panel", 24},
	{"77067", "CPT", "Screening mammogram, both breasts", 190},
	{"93000", "CPT", "Electrocardiogram with interpretation", 48},
	{"27447", "CPT", "Total knee replacement, surgeon fee", 2100},
	{"59400", "CPT", "Routine obstetric care with vaginal delivery", 3200},
	{"470", "DRG", "Major hip or knee joint replacement, inpatient", 24500},
	{"807", "DRG", "Vaginal delivery, inpatient", 7800},
}

var Payers = []string{"Alder", "Beacon", "Crestline", "Dovetail", "Evergreen", "Foxglove"}

var payerFactor = []float64{1.02, 1.11, 1.06, 0.91, 0.87, 0.98}

var Regions = []string{"Northeast", "Midwest", "South", "West"}

var regionFactor = []float64{1.18, 0.94, 0.89, 1.12}

var Plans = []string{"PPO", "HMO", "EPO"}

var planFactor = []float64{1.08, 0.92, 0.98}

const ProvidersPerRegion = 30

type Set struct {
	code     []uint8
	payer    []uint8
	plan     []uint8
	provider []uint16
	cents    []int32
	byCode   [][]int32
}

// Generate builds n deterministic rows. About 1.5% are placeholder or implausible values, as published files contain.
func Generate(n int, seed int64) *Set {
	r := rand.New(rand.NewSource(seed))
	providers := ProvidersPerRegion * len(Regions)
	provFactor := make([]float64, providers)
	for i := range provFactor {
		provFactor[i] = math.Exp(r.NormFloat64() * 0.22)
	}
	s := &Set{
		code: make([]uint8, n), payer: make([]uint8, n), plan: make([]uint8, n),
		provider: make([]uint16, n), cents: make([]int32, n), byCode: make([][]int32, len(Codes)),
	}
	for i := 0; i < n; i++ {
		c, p, pl, pr := r.Intn(len(Codes)), r.Intn(len(Payers)), r.Intn(len(Plans)), r.Intn(providers)
		v := Codes[c].Base * payerFactor[p] * planFactor[pl] * regionFactor[pr/ProvidersPerRegion] * provFactor[pr] * math.Exp(r.NormFloat64()*0.12)
		switch x := r.Float64(); {
		case x < 0.008:
			v = 0.01
		case x < 0.012:
			v = 999999.99
		case x < 0.015:
			v = Codes[c].Base * 25
		}
		s.code[i], s.payer[i], s.plan[i], s.provider[i] = uint8(c), uint8(p), uint8(pl), uint16(pr)
		s.cents[i] = int32(math.Round(v * 100))
		s.byCode[c] = append(s.byCode[c], int32(i))
	}
	return s
}

func (s *Set) Len() int { return len(s.cents) }

// Filter selects rows. Region, Plan and Payer are optional and empty means all.
type Filter struct {
	Code   string `json:"code"`
	Region string `json:"region"`
	Plan   string `json:"plan"`
	Payer  string `json:"payer"`
}

func CodeIndex(code string) int {
	for i, c := range Codes {
		if c.Code == code {
			return i
		}
	}
	return -1
}

func index(list []string, v string) (int, bool) {
	if v == "" {
		return -1, true
	}
	for i, x := range list {
		if x == v {
			return i, true
		}
	}
	return -1, false
}

type Stats struct {
	Name   string  `json:"name"`
	Region string  `json:"region,omitempty"`
	N      int     `json:"n"`
	P10    float64 `json:"p10"`
	P25    float64 `json:"p25"`
	Median float64 `json:"median"`
	P75    float64 `json:"p75"`
	P90    float64 `json:"p90"`
	VsAll  float64 `json:"vs_market_pct"`
}

type Result struct {
	Filter    Filter  `json:"filter"`
	Code      Code    `json:"code"`
	Market    Stats   `json:"market"`
	Payers    []Stats `json:"payers"`
	Scanned   int     `json:"rows_scanned"`
	Excluded  int     `json:"rows_excluded"`
	ElapsedMS float64 `json:"elapsed_ms"`
}

func percentile(sorted []int32, q float64) float64 {
	if len(sorted) == 0 {
		return 0
	}
	pos := q * float64(len(sorted)-1)
	lo := int(pos)
	hi := min(lo+1, len(sorted)-1)
	v := float64(sorted[lo]) + (pos-float64(lo))*float64(sorted[hi]-sorted[lo])
	return math.Round(v) / 100
}

func stats(name string, v []int32, market float64) Stats {
	sort.Slice(v, func(i, j int) bool { return v[i] < v[j] })
	st := Stats{Name: name, N: len(v), P10: percentile(v, .10), P25: percentile(v, .25), Median: percentile(v, .5), P75: percentile(v, .75), P90: percentile(v, .90)}
	if market > 0 && len(v) > 0 {
		st.VsAll = math.Round((st.Median/market-1)*1000) / 10
	}
	return st
}

// plausible drops placeholders and values more than 8x away from the code's typical rate.
func plausible(cents int32, base float64) bool {
	v := float64(cents) / 100
	return v >= base/8 && v <= base*8
}

type match struct {
	rows     []int32
	scanned  int
	excluded int
}

func (s *Set) match(f Filter) (int, match, bool) {
	c := CodeIndex(f.Code)
	region, ok1 := index(Regions, f.Region)
	plan, ok2 := index(Plans, f.Plan)
	payer, ok3 := index(Payers, f.Payer)
	if c < 0 || !ok1 || !ok2 || !ok3 {
		return 0, match{}, false
	}
	var m match
	for _, i := range s.byCode[c] {
		m.scanned++
		if region >= 0 && int(s.provider[i])/ProvidersPerRegion != region {
			continue
		}
		if plan >= 0 && int(s.plan[i]) != plan {
			continue
		}
		if payer >= 0 && int(s.payer[i]) != payer {
			continue
		}
		if !plausible(s.cents[i], Codes[c].Base) {
			m.excluded++
			continue
		}
		m.rows = append(m.rows, i)
	}
	return c, m, true
}

// Compare returns per-payer rate distributions. The payer filter is ignored so every payer stays on the chart.
func (s *Set) Compare(f Filter) (Result, bool) {
	all := f
	all.Payer = ""
	c, m, ok := s.match(all)
	if !ok {
		return Result{}, false
	}
	if _, valid := index(Payers, f.Payer); !valid {
		return Result{}, false
	}
	values := make([]int32, 0, len(m.rows))
	per := make([][]int32, len(Payers))
	for _, i := range m.rows {
		values = append(values, s.cents[i])
		per[s.payer[i]] = append(per[s.payer[i]], s.cents[i])
	}
	res := Result{Filter: f, Code: Codes[c], Market: stats("All payers", values, 0), Scanned: m.scanned, Excluded: m.excluded}
	for p, v := range per {
		if len(v) > 0 {
			res.Payers = append(res.Payers, stats(Payers[p], v, res.Market.Median))
		}
	}
	sort.Slice(res.Payers, func(i, j int) bool { return res.Payers[i].Median > res.Payers[j].Median })
	return res, true
}

// Providers returns one payer's median rate at each provider, highest first.
func (s *Set) Providers(f Filter) ([]Stats, bool) {
	if f.Payer == "" {
		return nil, false
	}
	_, m, ok := s.match(f)
	if !ok {
		return nil, false
	}
	per := map[int][]int32{}
	var all []int32
	for _, i := range m.rows {
		per[int(s.provider[i])] = append(per[int(s.provider[i])], s.cents[i])
		all = append(all, s.cents[i])
	}
	market := stats("", all, 0).Median
	out := make([]Stats, 0, len(per))
	for p, v := range per {
		st := stats(ProviderName(p), v, market)
		st.Region = Regions[p/ProvidersPerRegion]
		out = append(out, st)
	}
	sort.Slice(out, func(i, j int) bool {
		if out[i].Median != out[j].Median {
			return out[i].Median > out[j].Median
		}
		return out[i].Name < out[j].Name
	})
	return out, true
}

var nameA = []string{"Cedar", "Harbor", "Summit", "Prairie", "Lakeside", "Granite", "Juniper", "Meadow", "Canyon", "Bayview"}

var nameB = []string{"Medical Center", "Regional Hospital", "Health Partners"}

// ProviderName is a fictional name, unique per provider id.
func ProviderName(id int) string {
	local := id % ProvidersPerRegion
	return nameA[local%len(nameA)] + " " + nameB[local/len(nameA)] + " (" + Regions[id/ProvidersPerRegion] + ")"
}
