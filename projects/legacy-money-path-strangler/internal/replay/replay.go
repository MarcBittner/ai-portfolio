// Package replay sends recorded requests through the legacy and modern services and classifies every difference.
package replay

import (
	"math"
	"strconv"

	"strangler/internal/legacy"
	"strangler/internal/model"
	"strangler/internal/modern"
)

type Case struct {
	ID         string      `json:"id"`
	Endpoint   string      `json:"endpoint"`
	Note       string      `json:"note"`
	Order      model.Order `json:"order"`
	Sends      int         `json:"sends"`
	Commission string      `json:"commission,omitempty"`
	Bps        int         `json:"bps,omitempty"`
}

const (
	Match        = "match"
	Rounding     = "rounding"
	DoubleCharge = "double-charge"
	Stricter     = "stricter"
	Contract     = "contract-break"
)

var severity = map[string]int{Match: 0, Contract: 1, Rounding: 2, Stricter: 3, DoubleCharge: 4}

type Result struct {
	Case
	Class         string `json:"class"`
	Legacy        string `json:"legacy"`
	Modern        string `json:"modern"`
	LegacyCharges int    `json:"legacy_charges"`
	ModernCharges int    `json:"modern_charges"`
	DriftMinor    int64  `json:"drift_minor"`
	Detail        string `json:"detail"`
}

func ord(id, ccy, key string, lines ...model.Line) model.Order {
	return model.Order{Ref: id, Key: key, Currency: ccy, Lines: lines}
}

func ln(name, price string, qty, bps int) model.Line {
	return model.Line{Name: name, Price: price, Qty: qty, TaxBps: bps}
}

// Corpus is synthetic traffic shaped like award bookings, cash co-pays and hotel commission rebates.
func Corpus() []Case {
	return []Case{
		{ID: "Q1", Endpoint: "quote", Note: "cash co-pay with 8.25% tax", Order: ord("Q1", "USD", "", ln("carrier surcharge", "19.99", 1, 825))},
		{ID: "Q2", Endpoint: "quote", Note: "round number, no tax", Order: ord("Q2", "USD", "", ln("seat fee", "100.00", 1, 0))},
		{ID: "Q3", Endpoint: "quote", Note: "4.35 is not exactly representable as a float", Order: ord("Q3", "USD", "", ln("bag fee", "4.35", 1, 0))},
		{ID: "Q4", Endpoint: "quote", Note: "zero-decimal currency", Order: ord("Q4", "JPY", "", ln("airport tax", "15000", 1, 1000))},
		{ID: "Q5", Endpoint: "quote", Note: "client sent a fractional yen amount", Order: ord("Q5", "JPY", "", ln("airport tax", "1200.5", 1, 0))},
		{ID: "Q6", Endpoint: "quote", Note: "three tickets with 19% tax", Order: ord("Q6", "EUR", "", ln("fare tax", "33.33", 3, 1900))},
		{ID: "Q7", Endpoint: "quote", Note: "currency the new service does not list", Order: ord("Q7", "XYZ", "", ln("fee", "10.00", 1, 0))},
		{ID: "Q8", Endpoint: "quote", Note: "three small fees", Order: ord("Q8", "GBP", "", ln("fee", "0.10", 3, 0), ln("fee", "0.20", 1, 0))},
		{ID: "P1", Endpoint: "pay", Note: "single charge", Order: ord("P1", "USD", "k-p1", ln("booking", "250.00", 1, 0)), Sends: 1},
		{ID: "P2", Endpoint: "pay", Note: "client timed out and sent the same payment twice", Order: ord("P2", "USD", "k-p2", ln("booking", "250.00", 1, 0)), Sends: 2},
		{ID: "P3", Endpoint: "pay", Note: "three sends of a taxed booking", Order: ord("P3", "USD", "k-p3", ln("booking", "19.99", 1, 825)), Sends: 3},
		{ID: "R1", Endpoint: "rebate", Note: "member share of a hotel commission", Commission: "187.40", Bps: 1250},
		{ID: "R2", Endpoint: "rebate", Note: "round commission", Commission: "100.00", Bps: 1000},
	}
}

func minorOf(f float64, exp int) int64 { return int64(math.Round(f * math.Pow10(exp))) }

func Run() []Result {
	var out []Result
	for _, c := range Corpus() {
		out = append(out, one(c))
	}
	return out
}

func worse(r *Result, class, detail string) {
	if severity[class] >= severity[r.Class] {
		r.Class = class
		if detail != "" {
			r.Detail = detail
		}
	}
}

func one(c Case) Result {
	r := Result{Case: c, Class: Match}
	switch c.Endpoint {
	case "rebate":
		lg := (&legacy.Service{}).Rebate(c.Commission, c.Bps)
		md, err := modern.Rebate(c.Commission, c.Bps)
		if err != nil {
			worse(&r, Stricter, err.Error())
			return r
		}
		r.Legacy, r.Modern = strconv.FormatFloat(lg, 'f', 2, 64), model.FormatMinor(md, 2)
		r.DriftMinor = md - minorOf(lg, 2)
		if r.DriftMinor != 0 {
			worse(&r, Rounding, "legacy truncates the member's share; the new service rounds half-up")
		}
		worse(&r, Contract, "new body has rebate_minor, no shim for the field native clients read: rebate")
		return r
	}
	exp, ok := model.Exponent[c.Order.Currency]
	if !ok {
		exp = 2
	}
	lg := &legacy.Service{}
	md := modern.New()
	sends := max(c.Sends, 1)
	var lgAmt float64
	var mdRes modern.PayResult
	var mdErr error
	if c.Endpoint == "pay" {
		for i := 0; i < sends; i++ {
			lgAmt = lg.Pay(c.Order)
			mdRes, mdErr = md.Pay(c.Order)
		}
		r.LegacyCharges, r.ModernCharges = len(lg.Charges), len(md.Charges)
	} else {
		lgAmt = lg.Quote(c.Order)
		var t int64
		t, _, mdErr = modern.Total(c.Order)
		mdRes = modern.PayResult{TotalMinor: t, Currency: c.Order.Currency}
	}
	r.Legacy = model.FormatMinor(minorOf(lgAmt, exp), exp)
	if mdErr != nil {
		worse(&r, Stricter, "new service rejects: "+mdErr.Error()+"; legacy accepted and would have charged "+r.Legacy)
		return r
	}
	r.Modern = model.FormatMinor(mdRes.TotalMinor, exp)
	r.DriftMinor = mdRes.TotalMinor - minorOf(lgAmt, exp)
	if r.DriftMinor != 0 {
		worse(&r, Rounding, "legacy truncates a float sum; the new service sums exact minor units and rounds tax half-up per line")
	}
	if r.LegacyCharges > r.ModernCharges {
		worse(&r, DoubleCharge, "same payment sent more than once: legacy charged every time, the new service charged once")
	}
	return r
}

type Summary struct {
	Total   int            `json:"total"`
	ByClass map[string]int `json:"by_class"`
	Extra   int            `json:"extra_charges"`
}

func Summarize(rs []Result) Summary {
	s := Summary{Total: len(rs), ByClass: map[string]int{}}
	for _, r := range rs {
		s.ByClass[r.Class]++
		s.Extra += max(r.LegacyCharges-r.ModernCharges, 0)
	}
	return s
}
