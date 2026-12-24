package shaping

import (
	"bytes"
	"encoding/json"
	"maps"
	"math"
	"math/rand/v2"
	"slices"
	"sync"

	"inappqps/rtb"
)

// The invented market. Nothing in this file is visible to the shaping code: it only sees requests, bids and wins.

// chance of a bid by buyer and ID state, before format and country.
var bidChance = [buyers][ids]float64{{.34, .27, .36, .12}, {.22, .20, .22, .18}, {.42, 0, .45, 0}}

var bidFormat = [buyers][formats]float64{
	{1.3, 1.0, .6, .7, .5, .35}, {1.2, 1.2, .9, 1.1, 0, 0}, {0, .8, 0, 0, 1.1, 1.0},
}
var bidGeo = [buyers][geos]float64{{1, .9, 1, .9}, {1.1, 1.1, .6, .4}, {1, .9, .8, .9}}

// usual price in dollars per thousand impressions.
var price = [buyers][formats]float64{{15, 9, 5, 6, 2.2, .7}, {11, 10, 6.5, 8, 0, 0}, {0, 7, 0, 0, 3, 1.1}}
var priceGeo = [geos]float64{1, .7, .3, .15}
var outside = [formats]float64{9, 7, 4.5, 5, 1.8, .6} // best price of all other demand

// withoutSignal is what is left of an install buyer's bid chance when installs cannot be measured.
const withoutSignal = .04

// template is one gated request, reduced to what the replay needs. sig is a bit per buyer that lacks its signal.
type template struct {
	seg      int
	hold     bool
	eligible uint8
	missing  uint8
	codes    []string
}

const pool = 4000

// traffic builds the request pool once: every request as sent by a healthy SDK and by the faulty config.
var traffic = sync.OnceValue(func() (t [2][]template) {
	r := rand.New(rand.NewPCG(7, 212))
	var consents [8]string
	for mask := range consents {
		var v []int
		for b := range Buyers {
			if mask>>b&1 == 1 {
				v = append(v, Buyers[b].Vendor)
			}
		}
		consents[mask] = rtb.EncodeTC([]int{1, 2, 3, 4, 7}, v, mask%2 == 0)
	}
	for range pool {
		b := newRequest(r, consents)
		healthy := reduce(b, false)
		t[0], t[1] = append(t[0], healthy), append(t[1], healthy)
		if bytes.Contains(b, []byte(`"skadn"`)) {
			t[1][len(t[1])-1] = reduce(b, true)
		}
	}
	return t
})

// reduce runs the gate. faulty removes what the faulty config leaves out.
func reduce(b []byte, faulty bool) template {
	var r rtb.Request
	if err := json.Unmarshal(b, &r); err != nil {
		panic(err)
	}
	if faulty {
		r.Imp[0].Ext.SKAdN = nil
	}
	s := rtb.Sample()
	findings, consent, gdpr := rtb.Run(&r, s)
	t := template{}
	for _, f := range findings {
		t.hold = t.hold || f.Action == rtb.Hold
		t.codes = append(t.codes, f.Code)
	}
	id, f, g, ok := Classify(&r, s)
	if t.hold = t.hold || !ok; t.hold {
		return t
	}
	t.seg = segment(id, f, g)
	for i := range Buyers {
		if Buyers[i].Refuse(&r, consent, gdpr, f) == "" {
			t.eligible |= 1 << i
		}
		if Buyers[i].MissingSignal(&r, &r.Imp[0]) {
			t.missing |= 1 << i
		}
	}
	return t
}

func pick(r *rand.Rand, weights ...float64) int {
	u := r.Float64()
	for i, w := range weights {
		if u -= w; u < 0 {
			return i
		}
	}
	return len(weights) - 1
}

type obj = map[string]any

// newRequest writes one invented OpenRTB request, with the usual small share of faults.
func newRequest(r *rand.Rand, consents [8]string) []byte {
	s := rtb.Sample()
	app := s.Apps[pick(r, .3, .25, .3, .15)]
	ios := r.Float64() < .45
	kinds := map[string][]string{}
	for _, tag := range sortedKeys(app.Placements) {
		kinds[app.Placements[tag]] = append(kinds[app.Placements[tag]], tag)
	}
	names := sortedKeys(kinds)
	kind := names[r.IntN(len(names))]
	tag := kinds[kind][0]

	imp := obj{"id": "1", "tagid": tag, "bidfloor": .3, "displaymanager": "exchange-sdk", "displaymanagerver": "8.4.0"}
	video := obj{"mimes": []string{"video/mp4"}, "protocols": []int{3, 7}, "w": 390, "h": 844}
	switch kind {
	case "rewarded":
		imp["instl"], imp["rwdd"], imp["video"] = 1, 1, video
		if r.Float64() < .03 {
			delete(imp, "rwdd")
		}
	case "interstitial":
		if imp["video"] = video; r.Float64() < .8 {
			imp["instl"] = 1
		}
	case "app-open":
		imp["instl"], imp["banner"] = 1, obj{"w": 390, "h": 844}
	case "native":
		imp["native"] = obj{"ver": "1.2"}
	default:
		imp["banner"] = obj{"w": 320, "h": 50}
	}
	if imp["video"] != nil && r.Float64() < .01 {
		delete(video, "mimes")
	}

	country := pick(r, .45, .15, .25, .15)
	geo := obj{"country": GeoNames[country], "utcoffset": []int{-300, 60, -180, 330}[country]}
	if r.Float64() < .015 {
		geo["utcoffset"] = 540
	}
	device := obj{"ip": "203.0.113.77", "geo": geo}
	bundle := app.Android
	tracked := r.Float64() < .85
	if ios {
		bundle = app.IOS
		tracked = r.Float64() < .35
		if r.Float64() < .04 {
			bundle = app.Android
		}
		atts := 2
		if tracked {
			atts = 3
		}
		device["os"], device["ext"] = "iOS", obj{"atts": atts}
		imp["ext"] = obj{"skadn": obj{"versions": []string{"4.0"}, "sourceapp": app.IOS, "skadnetids": []string{Buyers[0].Network}}}
		if !tracked && r.Float64() < .03 {
			device["ifa"] = "6D92078A-8246-4BA4-AE5B-76104861E7DC"
		}
	} else {
		device["os"] = "Android"
	}
	if tracked {
		device["ifa"] = "38400000-8cf0-11bd-b23e-10b96e40000d"
	} else {
		device["lmt"] = 1
	}

	req := obj{"id": "r", "imp": []obj{imp}, "device": device}
	seller := app.Seller
	nodes := []obj{{"asi": rtb.Exchange, "sid": seller, "hp": 1}}
	if s.SellerType[seller] == "INTERMEDIARY" {
		nodes = append([]obj{{"asi": "northgate.example", "sid": "hollow-9", "hp": 1}}, nodes...)
	}
	complete := 1
	if r.Float64() < .02 {
		complete = 0
	}
	req["app"] = obj{"bundle": bundle, "publisher": obj{"id": seller}}
	req["source"] = obj{"schain": obj{"ver": "1.0", "complete": complete, "nodes": nodes}}
	regs := obj{}
	if app.Name == "Kart Hollow" {
		regs["coppa"] = 1
	}
	switch Geo(country) {
	case DEU:
		regs["gdpr"] = 1
		if r.Float64() >= .05 {
			mask := 0
			for b := range Buyers {
				if r.Float64() < .8 {
					mask |= 1 << b
				}
			}
			req["user"] = obj{"consent": consents[mask]}
		}
	case USA:
		if regs["us_privacy"] = "1YNN"; r.Float64() < .08 {
			regs["us_privacy"] = "1YYN"
		}
	}
	req["regs"] = regs
	b, err := json.Marshal(req)
	if err != nil {
		panic(err)
	}
	return b
}

// priceNoise holds log-normal factors around 1, so that a price costs one table look-up.
var priceNoise = sync.OnceValue(func() (t [4096]float64) {
	r := rand.New(rand.NewPCG(3, 9))
	for i := range t {
		t[i] = math.Exp(.45*r.NormFloat64() - .1)
	}
	return t
})

func sortedKeys[V any](m map[string]V) []string {
	return slices.Sorted(maps.Keys(m))
}
