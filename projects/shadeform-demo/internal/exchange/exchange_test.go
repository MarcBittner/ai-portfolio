package exchange

import (
	"errors"
	"fmt"
	"regexp"
	"strings"
	"sync"
	"testing"
)

func TestSeedShape(t *testing.T) {
	s := NewStore()
	if got := len(s.ListOffers(OfferFilter{})); got != 42 {
		t.Fatalf("offers = %d, want 40 marketplace + 2 spot", got)
	}
	if got := len(s.ListProviders()); got != 5 {
		t.Fatalf("providers = %d, want 5", got)
	}
	gpus, idle := 0, 0
	for _, c := range s.Fleet() {
		gpus += c.GPUs
		idle += c.Idle
	}
	if gpus != 144 || len(s.Fleet()) != 4 {
		t.Fatalf("fleet = %d clusters %d GPUs, want 4 and 144", len(s.Fleet()), gpus)
	}
	if idle != 40 {
		t.Fatalf("idle = %d, want 40", idle)
	}
	for _, o := range s.ListOffers(OfferFilter{}) {
		if o.InstanceHr != round2(o.PriceHr*float64(o.Count)) {
			t.Fatalf("instance price for %s is wrong", o.ID)
		}
	}
}

func TestOfferFiltersAndSort(t *testing.T) {
	s := NewStore()
	h200 := s.ListOffers(OfferFilter{GPU: "H200"})
	if len(h200) != 6 {
		t.Fatalf("H200 offers = %d, want 6", len(h200))
	}
	for i, o := range h200 {
		if o.GPU != "H200" || (i > 0 && h200[i-1].PriceHr > o.PriceHr) {
			t.Fatalf("H200 filter or default price sort broken at %d: %+v", i, o)
		}
	}
	for _, o := range s.ListOffers(OfferFilter{MaxPrice: 1.0, MinCount: 4, Interconnect: "PCIe"}) {
		if o.PriceHr > 1.0 || o.Count < 4 || o.Interconnect != "PCIe" {
			t.Fatalf("filter leaked %+v", o)
		}
	}
	desc := s.ListOffers(OfferFilter{Sort: "price_desc"})
	if desc[0].GPU != "B200" || desc[0].PriceHr != 5.99 {
		t.Fatalf("most expensive = %+v", desc[0])
	}
	if got := len(s.ListOffers(OfferFilter{Availability: "waitlist"})); got != 1 {
		t.Fatalf("waitlist = %d, want 1", got)
	}
	if got := len(s.ListOffers(OfferFilter{Availability: "spot"})); got != 2 {
		t.Fatalf("spot = %d, want 2", got)
	}
}

func TestCheapestThatFits(t *testing.T) {
	s := NewStore()
	fits, err := s.Fits(FitRequest{GPU: "H100 SXM", GPUs: 16})
	if err != nil || len(fits) == 0 {
		t.Fatalf("fits = %v, %v", fits, err)
	}
	if fits[0].Offer.ID != "off_09" || fits[0].Nodes != 2 || fits[0].HourlyTotal != 38.24 {
		t.Fatalf("cheapest 16x H100 = %+v", fits[0])
	}
	for i := 1; i < len(fits); i++ {
		if fits[i].HourlyTotal < fits[i-1].HourlyTotal {
			t.Fatalf("fits not sorted by total price")
		}
	}
	small, _ := s.Fits(FitRequest{GPU: "H100 SXM", GPUs: 3, Region: "eu-west"})
	for _, f := range small {
		if f.Offer.Region != "eu-west" || f.TotalGPUs != f.Nodes*f.Offer.Count || f.Wasted != f.TotalGPUs-3 || f.Wasted < 0 {
			t.Fatalf("bad small fit %+v", f)
		}
	}
	none, _ := s.Fits(FitRequest{GPU: "B200", GPUs: 64})
	if len(none) != 0 {
		t.Fatalf("64 B200 should not fit, got %d", len(none))
	}
	if _, err := s.Fits(FitRequest{GPU: "H100 SXM"}); !errors.Is(err, ErrInvalid) {
		t.Fatalf("zero GPUs must be invalid, got %v", err)
	}
}

func eventStates(in Instance) []string {
	var out []string
	for _, e := range in.Events {
		out = append(out, e.State)
	}
	return out
}

func TestLaunchHappyPath(t *testing.T) {
	s := NewStore()
	before := s.offer("off_01").Stock
	in, err := s.Launch(LaunchRequest{OfferID: "off_01", Job: JobSpec{Name: "demo"}}, "https://x.test")
	if err != nil {
		t.Fatal(err)
	}
	if in.State != StateRunning || in.Provider != "Cobaltline" || in.FellBack {
		t.Fatalf("instance = %+v", in)
	}
	if got := strings.Join(eventStates(in), ","); got != "requested,provisioning,running" {
		t.Fatalf("state machine = %s", got)
	}
	if s.offer("off_01").Stock != before-1 {
		t.Fatalf("stock not decremented")
	}
	if s.provider("cobaltline").Used != 1 {
		t.Fatalf("rate window not counted")
	}
	if !strings.Contains(in.Curl, "https://x.test/api/launch") || !strings.Contains(in.CLI, "mkt launch --offer off_01") {
		t.Fatalf("client commands: %q %q", in.Curl, in.CLI)
	}
}

func TestLaunchFallsBackOnOutage(t *testing.T) {
	s := NewStore()
	if _, err := s.SetOutage("brackenfield", true); err != nil {
		t.Fatal(err)
	}
	stock := s.offer("off_09").Stock
	in, err := s.Launch(LaunchRequest{OfferID: "off_09", Fallback: true}, "http://x")
	if err != nil {
		t.Fatal(err)
	}
	if !in.FellBack || in.Provider == "Brackenfield" || in.State != StateRunning {
		t.Fatalf("expected a running fallback away from Brackenfield, got %+v", in)
	}
	if len(in.Attempts) != 2 || in.Attempts[0].Outcome != "failed" || !strings.Contains(in.Attempts[0].Reason, "503") || in.Attempts[1].Outcome != "accepted" {
		t.Fatalf("attempts = %+v", in.Attempts)
	}
	if got := strings.Join(eventStates(in), ","); got != "requested,attempt_failed,fallback,provisioning,running" {
		t.Fatalf("state machine = %s", got)
	}
	if s.offer("off_09").Stock != stock {
		t.Fatalf("the failed provider's stock must not change")
	}
	if in.Provider != "Quillmoor" {
		t.Fatalf("next cheapest H100 is the Quillmoor spot offer, got %s", in.Provider)
	}
}

func TestLaunchRateLimitFallsBack(t *testing.T) {
	s := NewStore()
	if _, err := s.Launch(LaunchRequest{OfferID: "off_25", Fallback: true}, "http://x"); err != nil {
		t.Fatal(err)
	}
	in, err := s.Launch(LaunchRequest{OfferID: "off_25", Fallback: true}, "http://x")
	if err != nil {
		t.Fatal(err)
	}
	if !in.FellBack || !strings.Contains(in.Attempts[0].Reason, "429") {
		t.Fatalf("second Tessarae launch must hit the rate limit: %+v", in.Attempts)
	}
	s.NewRateWindow()
	again, err := s.Launch(LaunchRequest{OfferID: "off_26", Fallback: true}, "http://x")
	if err != nil || again.FellBack {
		t.Fatalf("a new window must allow the launch: %v %+v", err, again.Attempts)
	}
}

func TestLaunchNoFallbackFails(t *testing.T) {
	s := NewStore()
	_, _ = s.SetOutage("brackenfield", true)
	in, err := s.Launch(LaunchRequest{OfferID: "off_09"}, "http://x")
	if !errors.Is(err, ErrNoCapacity) || in.State != StateFailed || len(in.Attempts) != 1 {
		t.Fatalf("got %v %+v", err, in)
	}
	if got := s.ListInstances(); len(got) != 1 || got[0].State != StateFailed {
		t.Fatalf("failed instance must be recorded: %+v", got)
	}
}

func TestLaunchAllProvidersDown(t *testing.T) {
	s := NewStore()
	for _, p := range s.ListProviders() {
		_, _ = s.SetOutage(p.ID, true)
	}
	in, err := s.Launch(LaunchRequest{OfferID: "off_09", Fallback: true}, "http://x")
	if !errors.Is(err, ErrNoCapacity) || in.State != StateFailed {
		t.Fatalf("got %v %+v", err, in)
	}
	if len(in.Attempts) < 4 {
		t.Fatalf("expected every provider tried, got %d attempts", len(in.Attempts))
	}
}

func TestAdaptersRenderSameJob(t *testing.T) {
	s := NewStore()
	in, err := s.Launch(LaunchRequest{OfferID: "off_01", Job: JobSpec{Name: "tune", Image: "reg.example/t:2", GPUs: 4, Runtime: "nomad"}}, "http://x")
	if err != nil {
		t.Fatal(err)
	}
	k, n := in.Renders["kubernetes"], in.Renders["nomad"]
	for _, want := range []string{"tune", "reg.example/t:2", in.Placement} {
		if !strings.Contains(k, want) || !strings.Contains(n, want) {
			t.Fatalf("%q missing from a render:\n%s\n%s", want, k, n)
		}
	}
	if !strings.Contains(k, "nvidia.com/gpu: 4") || !strings.Contains(n, `device "nvidia/gpu" { count = 4 }`) {
		t.Fatalf("GPU count not rendered:\n%s\n%s", k, n)
	}
	amd, err := s.Launch(LaunchRequest{OfferID: "off_14"}, "http://x")
	if err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(amd.Renders["kubernetes"], "amd.com/gpu: 8") || !strings.Contains(amd.Renders["nomad"], "amd/gpu") {
		t.Fatalf("MI300X must use the AMD device plugin names")
	}
}

func TestLaunchValidation(t *testing.T) {
	s := NewStore()
	bad := []LaunchRequest{
		{OfferID: "off_01", Job: JobSpec{Runtime: "slurm"}},
		{OfferID: "off_01", Job: JobSpec{Name: "Bad Name"}},
		{OfferID: "off_01", Job: JobSpec{GPUs: 9}},
		{OfferID: "off_01", Job: JobSpec{Image: "a b"}},
	}
	for _, r := range bad {
		if _, err := s.Launch(r, "http://x"); !errors.Is(err, ErrInvalid) {
			t.Fatalf("%+v should be invalid, got %v", r, err)
		}
	}
	if _, err := s.Launch(LaunchRequest{OfferID: "nope"}, "http://x"); !errors.Is(err, ErrNotFound) {
		t.Fatalf("unknown offer: %v", err)
	}
	if len(s.ListInstances()) != 0 {
		t.Fatalf("rejected requests must not create instances")
	}
}

func TestQuoteScenarios(t *testing.T) {
	s := NewStore()
	sc := Scenarios()
	if len(sc) != 3 {
		t.Fatalf("want 3 scenarios")
	}
	a, err := s.RequestQuotes(sc[0].Input)
	if err != nil {
		t.Fatal(err)
	}
	if len(a.Quotes) != 2 || a.Best != "brackenfield" || a.Quotes[0].PriceHr != 2.22 || a.Quotes[1].ProviderID != "cobaltline" || a.Quotes[1].PriceHr != 2.72 {
		t.Fatalf("scenario 1 quotes = %+v", a.Quotes)
	}
	if len(a.Declines) != 3 || a.Fanout != 5 {
		t.Fatalf("scenario 1 declines = %+v", a.Declines)
	}
	for _, d := range a.Declines {
		if d.ProviderID == "harrowgate" && !strings.Contains(d.Reason, "Ethernet") {
			t.Fatalf("harrowgate reason = %q", d.Reason)
		}
	}
	b, _ := s.RequestQuotes(sc[1].Input)
	if len(b.Quotes) != 3 {
		t.Fatalf("scenario 2 = %d quotes, want 3", len(b.Quotes))
	}
	leads := map[int]bool{}
	for _, q := range b.Quotes {
		leads[q.LeadDays] = true
	}
	if len(leads) != 3 {
		t.Fatalf("lead times should differ across providers: %+v", b.Quotes)
	}
	c, _ := s.RequestQuotes(sc[2].Input)
	if len(c.Quotes) != 1 || c.Quotes[0].ProviderID != "cobaltline" || len(c.Declines) != 4 {
		t.Fatalf("scenario 3 = %+v / %+v", c.Quotes, c.Declines)
	}
	for _, d := range c.Declines {
		if d.ProviderID == "tessarae" && !strings.Contains(d.Reason, "exceeds") {
			t.Fatalf("tessarae reason = %q", d.Reason)
		}
	}
	if got := len(s.ListQuoteRequests()); got != 3 {
		t.Fatalf("history = %d", got)
	}
}

func TestQuoteMath(t *testing.T) {
	s := NewStore()
	q, _ := s.RequestQuotes(Scenarios()[0].Input)
	top := q.Quotes[0]
	if top.MonthlyTotal != round2(top.PriceHr*730*64) || top.CommitTotal != round2(top.MonthlyTotal*12) {
		t.Fatalf("totals do not follow from the rate: %+v", top)
	}
	longer, _ := s.RequestQuotes(QuoteInput{GPU: "H100 SXM", Interconnect: "InfiniBand", Quantity: 64, Region: "us-east", TermMonths: 36})
	if longer.Quotes[0].PriceHr >= top.PriceHr {
		t.Fatalf("a longer term must price lower: %v vs %v", longer.Quotes[0].PriceHr, top.PriceHr)
	}
}

func TestQuoteValidationAndAccept(t *testing.T) {
	s := NewStore()
	in := Scenarios()[0].Input
	in.TermMonths = 6
	if _, err := s.RequestQuotes(in); !errors.Is(err, ErrInvalid) || !strings.Contains(err.Error(), "12 months") {
		t.Fatalf("6-month term: %v", err)
	}
	in = Scenarios()[0].Input
	in.Quantity = 0
	if _, err := s.RequestQuotes(in); !errors.Is(err, ErrInvalid) {
		t.Fatalf("zero quantity: %v", err)
	}
	if len(s.ListQuoteRequests()) != 0 {
		t.Fatalf("invalid requests must not be recorded")
	}
	qr, _ := s.RequestQuotes(Scenarios()[0].Input)
	if _, err := s.AcceptQuote(qr.ID, "harrowgate"); !errors.Is(err, ErrInvalid) {
		t.Fatalf("accepting a declined provider: %v", err)
	}
	got, err := s.AcceptQuote(qr.ID, "brackenfield")
	if err != nil || got.Accepted != "brackenfield" {
		t.Fatalf("accept: %v %+v", err, got)
	}
	if _, err := s.AcceptQuote(qr.ID, "cobaltline"); !errors.Is(err, ErrInvalid) {
		t.Fatalf("second accept must fail: %v", err)
	}
	if _, err := s.AcceptQuote("rq_nope", "x"); !errors.Is(err, ErrNotFound) {
		t.Fatalf("unknown request: %v", err)
	}
}

func TestQuoteFanOutConcurrent(t *testing.T) {
	s := NewStore()
	var wg sync.WaitGroup
	for i := 0; i < 20; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			if _, err := s.RequestQuotes(Scenarios()[i%3].Input); err != nil {
				t.Error(err)
			}
		}()
	}
	wg.Wait()
	if len(s.ListQuoteRequests()) != 20 {
		t.Fatalf("lost requests")
	}
}

func TestProviderListingAndRecallPreempts(t *testing.T) {
	s := NewStore()
	if _, err := s.ListCapacity("quillmoor", ListingRequest{GPU: "H100 SXM", Count: 8, Region: "us-east", PriceHr: 1.5}); !errors.Is(err, ErrInvalid) {
		t.Fatalf("Quillmoor does not operate in us-east: %v", err)
	}
	if _, err := s.ListCapacity("ghost", ListingRequest{GPU: "H100 SXM", Count: 8, Region: "us-east", PriceHr: 1.5}); !errors.Is(err, ErrNotFound) {
		t.Fatalf("unknown provider: %v", err)
	}
	l, err := s.ListCapacity("harrowgate", ListingRequest{GPU: "H200", Count: 8, Region: "us-east", Interconnect: "InfiniBand", PriceHr: 2.1})
	if err != nil {
		t.Fatal(err)
	}
	spot := s.ListOffers(OfferFilter{Availability: "spot"})
	if len(spot) != 3 {
		t.Fatalf("spot offers = %d, want 3", len(spot))
	}
	in, err := s.Launch(LaunchRequest{OfferID: l.OfferID}, "http://x")
	if err != nil || in.Provider != "Harrowgate" {
		t.Fatalf("launch on the spot offer: %v %+v", err, in)
	}
	res, err := s.Recall(l.ID)
	if err != nil || len(res.Preempted) != 1 || res.Preempted[0] != in.ID {
		t.Fatalf("recall: %v %+v", err, res)
	}
	got := s.ListInstances()[0]
	if got.State != StatePreempted || got.Events[len(got.Events)-1].State != StatePreempted {
		t.Fatalf("instance after recall: %+v", got)
	}
	if len(s.ListOffers(OfferFilter{Availability: "spot"})) != 2 || s.offer(l.OfferID) != nil {
		t.Fatalf("recalled offer must leave the marketplace")
	}
	if _, err := s.Recall(l.ID); !errors.Is(err, ErrInvalid) {
		t.Fatalf("double recall: %v", err)
	}
	if _, err := s.Recall("lst_nope"); !errors.Is(err, ErrNotFound) {
		t.Fatalf("unknown listing: %v", err)
	}
}

func TestFleetSellAndRecall(t *testing.T) {
	s := NewStore()
	c, err := s.SellIdle("orchard-east")
	if err != nil || c.ListingID == "" {
		t.Fatalf("sell: %v %+v", err, c)
	}
	var found *Offer
	for _, o := range s.ListOffers(OfferFilter{Availability: "spot", Provider: "myfleet"}) {
		o := o
		found = &o
	}
	if found == nil || found.Count != 14 || found.GPU != "H100 SXM" || found.PriceHr != 1.85 {
		t.Fatalf("fleet listing offer = %+v", found)
	}
	if _, err := s.SellIdle("orchard-east"); !errors.Is(err, ErrInvalid) {
		t.Fatalf("double sell: %v", err)
	}
	if _, err := s.SellIdle("denver-onsite"); !errors.Is(err, ErrInvalid) || !strings.Contains(err.Error(), "restricted") {
		t.Fatalf("restricted cluster must refuse: %v", err)
	}
	if _, err := s.SellIdle("nope"); !errors.Is(err, ErrNotFound) {
		t.Fatalf("unknown cluster: %v", err)
	}
	if _, err := s.Launch(LaunchRequest{OfferID: found.ID, Job: JobSpec{GPUs: 14}}, "http://x"); err != nil {
		t.Fatal(err)
	}
	c, res, err := s.RecallIdle("orchard-east")
	if err != nil || c.ListingID != "" || len(res.Preempted) != 1 || c.Earned <= 0 {
		t.Fatalf("recall: %v %+v %+v", err, c, res)
	}
	if _, _, err := s.RecallIdle("orchard-east"); !errors.Is(err, ErrInvalid) {
		t.Fatalf("recall with nothing listed: %v", err)
	}
}

func TestResetRestoresSeed(t *testing.T) {
	s := NewStore()
	_, _ = s.SetOutage("cobaltline", true)
	_, _ = s.Launch(LaunchRequest{OfferID: "off_09", Fallback: true}, "http://x")
	_, _ = s.RequestQuotes(Scenarios()[0].Input)
	_, _ = s.SellIdle("marlow-eu")
	s.Reset()
	if len(s.ListInstances()) != 0 || len(s.ListQuoteRequests()) != 0 || len(s.ListOffers(OfferFilter{})) != 42 {
		t.Fatalf("reset left state behind")
	}
	for _, p := range s.ListProviders() {
		if p.Outage || p.Used != 0 {
			t.Fatalf("provider %s not reset", p.ID)
		}
	}
	for _, c := range s.Fleet() {
		if c.ListingID != "" {
			t.Fatalf("cluster %s still listed", c.ID)
		}
	}
}

func TestOfferIDsOneFormat(t *testing.T) {
	s := NewStore()
	l, err := s.ListCapacity("cobaltline", ListingRequest{GPU: "A100 80GB", Count: 8, Region: "us-east", Interconnect: "Ethernet", PriceHr: 1.45})
	if err != nil {
		t.Fatal(err)
	}
	if l.ID != "lst_0003" || l.OfferID != "off_"+fmt.Sprintf("%02d", len(seedOffers)+3) {
		t.Fatalf("listing %s offer %s", l.ID, l.OfferID)
	}
	re := regexp.MustCompile(`^off_\d{2}$`)
	for _, o := range s.Offers {
		if !re.MatchString(o.ID) {
			t.Fatalf("offer id %q is not off_NN", o.ID)
		}
	}
}
