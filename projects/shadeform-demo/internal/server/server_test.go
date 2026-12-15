package server

import (
	"bytes"
	"encoding/json"
	"io"
	"net/http"
	"net/http/cookiejar"
	"net/http/httptest"
	"strings"
	"testing"
	"testing/fstest"
)

var testWeb = fstest.MapFS{
	"index.html": {Data: []byte("<html>marketplace</html>")},
}

type client struct {
	t   *testing.T
	c   *http.Client
	url string
}

func newClient(t *testing.T) *client {
	t.Helper()
	ts := httptest.NewServer(New(testWeb).Handler())
	t.Cleanup(ts.Close)
	jar, _ := cookiejar.New(nil)
	return &client{t: t, c: &http.Client{Jar: jar}, url: ts.URL}
}

func (c *client) do(method, path string, body any, out any) int {
	c.t.Helper()
	var rd io.Reader
	if body != nil {
		b, _ := json.Marshal(body)
		rd = bytes.NewReader(b)
	}
	req, _ := http.NewRequest(method, c.url+path, rd)
	if body != nil {
		req.Header.Set("Content-Type", "application/json")
	}
	res, err := c.c.Do(req)
	if err != nil {
		c.t.Fatal(err)
	}
	defer res.Body.Close()
	if out != nil {
		if err := json.NewDecoder(res.Body).Decode(out); err != nil {
			c.t.Fatalf("%s %s: bad json: %v", method, path, err)
		}
	}
	return res.StatusCode
}

type offer struct {
	ID           string  `json:"id"`
	Provider     string  `json:"provider"`
	GPU          string  `json:"gpu"`
	Availability string  `json:"availability"`
	PriceHr      float64 `json:"price_per_gpu_hr"`
	Count        int     `json:"count"`
}

func TestHealth(t *testing.T) {
	c := newClient(t)
	var h map[string]string
	if code := c.do("GET", "/health", nil, &h); code != 200 || h["status"] != "ok" {
		t.Fatalf("health = %d %v", code, h)
	}
}

func TestIndexServed(t *testing.T) {
	c := newClient(t)
	res, err := c.c.Get(c.url + "/")
	if err != nil {
		t.Fatal(err)
	}
	b, _ := io.ReadAll(res.Body)
	res.Body.Close()
	if res.StatusCode != 200 || !strings.Contains(string(b), "marketplace") {
		t.Fatalf("index = %d %q", res.StatusCode, b)
	}
}

func TestOffersScreen(t *testing.T) {
	c := newClient(t)
	var all []offer
	if code := c.do("GET", "/api/offers", nil, &all); code != 200 || len(all) != 42 {
		t.Fatalf("offers = %d (%d)", len(all), code)
	}
	var h200 []offer
	c.do("GET", "/api/offers?gpu=H200&sort=price_desc&max_price=4", nil, &h200)
	if len(h200) == 0 {
		t.Fatalf("no H200 offers")
	}
	for i, o := range h200 {
		if o.GPU != "H200" || o.PriceHr > 4 || (i > 0 && h200[i-1].PriceHr < o.PriceHr) {
			t.Fatalf("filter/sort wrong at %d: %+v", i, o)
		}
	}
	var fits []struct {
		Offer       offer   `json:"offer"`
		Nodes       int     `json:"nodes"`
		HourlyTotal float64 `json:"hourly_total"`
	}
	code := c.do("POST", "/api/fit", map[string]any{"gpu": "H100 SXM", "gpus": 16}, &fits)
	if code != 200 || len(fits) < 2 || fits[0].Offer.Provider != "Brackenfield" || fits[0].Nodes != 2 {
		t.Fatalf("fit = %d %+v", code, fits)
	}
	var e map[string]string
	if code := c.do("POST", "/api/fit", map[string]any{"gpu": "H100 SXM", "gpus": 0}, &e); code != 400 {
		t.Fatalf("zero GPUs = %d", code)
	}
	if code := c.do("POST", "/api/fit", map[string]any{"gpu": "H100 SXM", "gpus": 2, "bogus": 1}, &e); code != 400 {
		t.Fatalf("unknown field = %d", code)
	}
}

func TestLaunchScreenFallback(t *testing.T) {
	c := newClient(t)
	var prov map[string]any
	if code := c.do("POST", "/api/providers/brackenfield/outage", map[string]any{"down": true}, &prov); code != 200 || prov["outage"] != true {
		t.Fatalf("outage = %d %v", code, prov)
	}
	var in struct {
		State    string            `json:"state"`
		Provider string            `json:"provider"`
		FellBack bool              `json:"fell_back"`
		Renders  map[string]string `json:"renders"`
		Curl     string            `json:"curl"`
		CLI      string            `json:"cli"`
		Attempts []struct {
			Outcome string `json:"outcome"`
			Reason  string `json:"reason"`
		} `json:"attempts"`
	}
	body := map[string]any{"offer_id": "off_09", "fallback": true, "job": map[string]any{"name": "tune", "runtime": "nomad"}}
	if code := c.do("POST", "/api/launch", body, &in); code != 200 {
		t.Fatalf("launch = %d", code)
	}
	if in.State != "running" || !in.FellBack || in.Provider == "Brackenfield" || len(in.Attempts) != 2 || !strings.Contains(in.Attempts[0].Reason, "503") {
		t.Fatalf("instance = %+v", in)
	}
	if !strings.Contains(in.Renders["kubernetes"], "batch/v1") || !strings.Contains(in.Renders["nomad"], `job "tune"`) {
		t.Fatalf("both adapters must render the job")
	}
	if !strings.HasPrefix(in.Curl, "curl -X POST http://") || !strings.Contains(in.CLI, "--runtime nomad") {
		t.Fatalf("commands: %q %q", in.Curl, in.CLI)
	}
	var list []map[string]any
	c.do("GET", "/api/instances", nil, &list)
	if len(list) != 1 {
		t.Fatalf("instances = %d", len(list))
	}

	body["fallback"] = false
	var fail struct {
		Error    string         `json:"error"`
		Instance map[string]any `json:"instance"`
	}
	if code := c.do("POST", "/api/launch", body, &fail); code != 502 || fail.Instance["state"] != "failed" || fail.Error == "" {
		t.Fatalf("no-fallback launch = %d %+v", code, fail)
	}
	if code := c.do("POST", "/api/launch", map[string]any{"offer_id": "nope"}, &fail); code != 404 {
		t.Fatalf("unknown offer = %d", code)
	}
	if code := c.do("POST", "/api/providers/ghost/outage", map[string]any{"down": true}, &fail); code != 404 {
		t.Fatalf("unknown provider = %d", code)
	}
}

func TestReservedScreen(t *testing.T) {
	c := newClient(t)
	var sc []struct {
		Name  string         `json:"name"`
		Input map[string]any `json:"input"`
	}
	if c.do("GET", "/api/quote-scenarios", nil, &sc); len(sc) != 3 {
		t.Fatalf("scenarios = %d", len(sc))
	}
	var qr struct {
		ID     string `json:"id"`
		Best   string `json:"best_provider_id"`
		Quotes []struct {
			ProviderID string `json:"provider_id"`
		} `json:"quotes"`
		Declines []struct {
			Reason string `json:"reason"`
		} `json:"declines"`
		Accepted string `json:"accepted_provider_id"`
	}
	if code := c.do("POST", "/api/quotes", sc[0].Input, &qr); code != 200 || len(qr.Quotes) != 2 || len(qr.Declines) != 3 || qr.Best != "brackenfield" {
		t.Fatalf("quotes = %d %+v", code, qr)
	}
	var list []map[string]any
	c.do("GET", "/api/quotes", nil, &list)
	if len(list) != 1 {
		t.Fatalf("history = %d", len(list))
	}
	if code := c.do("POST", "/api/quotes/"+qr.ID+"/accept", map[string]any{"provider_id": "brackenfield"}, &qr); code != 200 || qr.Accepted != "brackenfield" {
		t.Fatalf("accept = %d %+v", code, qr)
	}
	short := sc[0].Input
	short["term_months"] = 6
	var e map[string]string
	if code := c.do("POST", "/api/quotes", short, &e); code != 400 || !strings.Contains(e["error"], "12 months") {
		t.Fatalf("short term = %d %v", code, e)
	}
}

func TestProviderSideListAndRecall(t *testing.T) {
	c := newClient(t)
	var l struct {
		ID      string `json:"id"`
		OfferID string `json:"offer_id"`
	}
	req := map[string]any{"gpu": "H200", "count": 8, "region": "us-east", "interconnect": "InfiniBand", "price_per_gpu_hr": 2.2}
	if code := c.do("POST", "/api/providers/cobaltline/listings", req, &l); code != 200 || l.ID == "" {
		t.Fatalf("list = %d %+v", code, l)
	}
	var spot []offer
	c.do("GET", "/api/offers?availability=spot", nil, &spot)
	if len(spot) != 3 {
		t.Fatalf("spot offers = %d", len(spot))
	}
	var in map[string]any
	if code := c.do("POST", "/api/launch", map[string]any{"offer_id": l.OfferID}, &in); code != 200 {
		t.Fatalf("launch on spot = %d", code)
	}
	var rec struct {
		Preempted []string `json:"preempted_instances"`
	}
	if code := c.do("POST", "/api/listings/"+l.ID+"/recall", nil, &rec); code != 200 || len(rec.Preempted) != 1 {
		t.Fatalf("recall = %d %+v", code, rec)
	}
	c.do("GET", "/api/offers?availability=spot", nil, &spot)
	if len(spot) != 2 {
		t.Fatalf("spot after recall = %d", len(spot))
	}
	var list []struct {
		State string `json:"state"`
	}
	c.do("GET", "/api/instances", nil, &list)
	if list[0].State != "preempted" {
		t.Fatalf("instance state = %s", list[0].State)
	}
	var e map[string]string
	req["region"] = "eu-west"
	if code := c.do("POST", "/api/providers/cobaltline/listings", req, &e); code != 400 {
		t.Fatalf("wrong region = %d", code)
	}
}

func TestFleetScreen(t *testing.T) {
	c := newClient(t)
	var fleet []struct {
		ID        string `json:"id"`
		GPUs      int    `json:"gpus"`
		ListingID string `json:"listing_id"`
	}
	c.do("GET", "/api/fleet", nil, &fleet)
	total := 0
	for _, f := range fleet {
		total += f.GPUs
	}
	if len(fleet) != 4 || total != 144 {
		t.Fatalf("fleet = %d clusters %d GPUs", len(fleet), total)
	}
	if code := c.do("POST", "/api/fleet/orchard-east/sell", nil, nil); code != 200 {
		t.Fatalf("sell = %d", code)
	}
	var e map[string]string
	if code := c.do("POST", "/api/fleet/denver-onsite/sell", nil, &e); code != 400 || !strings.Contains(e["error"], "restricted") {
		t.Fatalf("restricted = %d %v", code, e)
	}
	var spot []offer
	c.do("GET", "/api/offers?availability=spot&provider=myfleet", nil, &spot)
	if len(spot) != 1 || spot[0].Count != 14 {
		t.Fatalf("fleet listing in offers: %+v", spot)
	}
	if code := c.do("POST", "/api/fleet/orchard-east/recall", nil, nil); code != 200 {
		t.Fatalf("recall = %d", code)
	}
	c.do("GET", "/api/offers?availability=spot&provider=myfleet", nil, &spot)
	if len(spot) != 0 {
		t.Fatalf("recalled capacity still on the marketplace")
	}
}

func TestSessionsAreIsolatedAndResettable(t *testing.T) {
	ts := httptest.NewServer(New(testWeb).Handler())
	defer ts.Close()
	mk := func() *client {
		jar, _ := cookiejar.New(nil)
		return &client{t: t, c: &http.Client{Jar: jar}, url: ts.URL}
	}
	a, b := mk(), mk()
	a.do("POST", "/api/providers/cobaltline/outage", map[string]any{"down": true}, nil)
	var pa, pb struct {
		Providers []struct {
			ID     string `json:"id"`
			Outage bool   `json:"outage"`
		} `json:"providers"`
	}
	a.do("GET", "/api/meta", nil, &pa)
	b.do("GET", "/api/meta", nil, &pb)
	if !pa.Providers[0].Outage || pb.Providers[0].Outage {
		t.Fatalf("one visitor's outage leaked to another: %+v %+v", pa, pb)
	}
	if code := a.do("POST", "/api/reset", nil, nil); code != 200 {
		t.Fatalf("reset = %d", code)
	}
	a.do("GET", "/api/meta", nil, &pa)
	if pa.Providers[0].Outage {
		t.Fatalf("reset did not restore the seed")
	}
}
