package rtb

import (
	"embed"
	"encoding/json"
	"strings"
	"sync"
)

//go:embed data
var files embed.FS

// Exchange is this exchange's own domain in app-ads.txt and in supply chains.
const Exchange = "exchange.example"

type App struct {
	Name       string            `json:"name"`
	IOS        string            `json:"ios"`
	Android    string            `json:"android"`
	Domain     string            `json:"domain"`
	Seller     string            `json:"seller"`
	Placements map[string]string `json:"placements"`
}

type AdsLine struct{ Domain, ID, Relationship string }

// Supply is what the exchange knows about sellers and apps before a request arrives.
type Supply struct {
	Apps       []App
	SellerType map[string]string
	AdsText    map[string]string
	ads        map[string][]AdsLine
	byBundle   map[string]*App
}

// ParseAppAds reads app-ads.txt: comments, extension fields and variables are skipped.
func ParseAppAds(text string) []AdsLine {
	var out []AdsLine
	for line := range strings.Lines(text) {
		line, _, _ = strings.Cut(line, "#")
		line, _, _ = strings.Cut(line, ";")
		f := strings.Split(line, ",")
		if len(f) < 3 {
			continue
		}
		out = append(out, AdsLine{strings.ToLower(strings.TrimSpace(f[0])), strings.TrimSpace(f[1]), strings.ToUpper(strings.TrimSpace(f[2]))})
	}
	return out
}

// Sample is the invented directory: four apps, four sellers and their app-ads.txt files.
var Sample = sync.OnceValue(func() *Supply {
	s := &Supply{SellerType: map[string]string{}, AdsText: map[string]string{}, ads: map[string][]AdsLine{}, byBundle: map[string]*App{}}
	read := func(name string) []byte {
		b, err := files.ReadFile("data/" + name)
		if err != nil {
			panic(err)
		}
		return b
	}
	if err := json.Unmarshal(read("apps.json"), &s.Apps); err != nil {
		panic(err)
	}
	var sellers struct {
		Sellers []struct {
			ID   string `json:"seller_id"`
			Type string `json:"seller_type"`
		} `json:"sellers"`
	}
	if err := json.Unmarshal(read("sellers.json"), &sellers); err != nil {
		panic(err)
	}
	for _, x := range sellers.Sellers {
		s.SellerType[x.ID] = x.Type
	}
	for i := range s.Apps {
		a := &s.Apps[i]
		s.byBundle[a.IOS], s.byBundle[a.Android] = a, a
		s.AdsText[a.Domain] = string(read("app-ads." + a.Domain + ".txt"))
		s.ads[a.Domain] = ParseAppAds(s.AdsText[a.Domain])
	}
	return s
})

// clock holds the UTC offsets in minutes that phones in a country show, summer time included.
var clock = map[string][2]int{
	"USA": {-600, -240}, "CAN": {-480, -150}, "MEX": {-480, -300}, "BRA": {-300, -120}, "GBR": {0, 60}, "DEU": {60, 120},
	"FRA": {60, 120}, "ESP": {0, 120}, "ITA": {60, 120}, "IND": {330, 330}, "JPN": {540, 540}, "AUS": {480, 660},
}

var alpha3 = map[string]string{
	"US": "USA", "CA": "CAN", "MX": "MEX", "BR": "BRA", "GB": "GBR", "DE": "DEU", "FR": "FRA", "ES": "ESP", "IT": "ITA", "IN": "IND", "JP": "JPN", "AU": "AUS",
}

// SampleRequest is a request the reader can load into the editor.
type SampleRequest struct {
	Title string `json:"title"`
	Body  string `json:"body"`
}

// Samples returns the example requests in file order, with the layout of the files.
func Samples() []SampleRequest {
	list, err := files.ReadDir("data/samples")
	if err != nil {
		panic(err)
	}
	var out []SampleRequest
	for _, f := range list {
		b, _ := files.ReadFile("data/samples/" + f.Name())
		var x struct {
			Title   string          `json:"title"`
			Request json.RawMessage `json:"request"`
		}
		if err := json.Unmarshal(b, &x); err != nil {
			panic(err)
		}
		out = append(out, SampleRequest{x.Title, strings.ReplaceAll(string(x.Request), "\n  ", "\n")})
	}
	return out
}

// AppAdsOf returns the name of an app and the app-ads.txt of its developer.
func (s *Supply) AppAdsOf(bundle string) (name, text string) {
	if a := s.byBundle[bundle]; a != nil {
		return a.Name, s.AdsText[a.Domain]
	}
	return "", ""
}
