package exchange

import (
	"errors"
	"fmt"
	"regexp"
	"sort"
	"strings"
)

type JobSpec struct {
	Name    string `json:"name"`
	Image   string `json:"image"`
	GPUs    int    `json:"gpus"`
	Runtime string `json:"runtime"`
}

type LaunchRequest struct {
	OfferID  string  `json:"offer_id"`
	Job      JobSpec `json:"job"`
	Fallback bool    `json:"fallback"`
}

var ErrNoCapacity = errors.New("no provider could place the job")

var nameRE = regexp.MustCompile(`^[a-z0-9]([a-z0-9-]{0,38}[a-z0-9])?$`)

func (s *Store) Launch(req LaunchRequest, baseURL string) (Instance, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	first := s.offer(req.OfferID)
	if first == nil {
		return Instance{}, fmt.Errorf("%w: offer %q", ErrNotFound, req.OfferID)
	}
	job := req.Job
	if job.Runtime == "" {
		job.Runtime = "kubernetes"
	}
	ad, ok := adapters[job.Runtime]
	if !ok {
		return Instance{}, invalid("runtime must be one of %v", RuntimeNames())
	}
	if job.Name == "" {
		job.Name = "train-job"
	}
	if !nameRE.MatchString(job.Name) {
		return Instance{}, invalid("job name must be lowercase letters, digits and dashes (max 40)")
	}
	if job.Image == "" {
		job.Image = "registry.example/trainer:1.4"
	}
	if strings.ContainsAny(job.Image, " \t\n\"'") || len(job.Image) > 120 {
		return Instance{}, invalid("image reference is not valid")
	}
	if job.GPUs == 0 {
		job.GPUs = first.Count
	}
	if job.GPUs < 1 || job.GPUs > first.Count {
		return Instance{}, invalid("job asks for %d GPUs but %s has %d per instance", job.GPUs, first.ID, first.Count)
	}
	in := &Instance{ID: s.next("i"), GPU: first.GPU, Job: job, Events: []Event{}, Attempts: []Attempt{}}
	in.Curl, in.CLI = clientCommands(baseURL, req.OfferID, job, req.Fallback)
	in.Events = append(in.Events, Event{State: "requested", AtMS: 0, Note: fmt.Sprintf("POST /api/launch accepted; adapter %s", ad.Name())})
	s.Instances = append([]*Instance{in}, s.Instances...)

	tried := map[string]bool{}
	clock := 0
	cand := first
	for cand != nil {
		tried[cand.ProviderID] = true
		p := s.provider(cand.ProviderID)
		reason := ""
		switch {
		case cand.Stock < 1:
			reason = "409 sold_out: no stock left on this offer"
		case p.Outage:
			reason = fmt.Sprintf("503 provider_unavailable: %s API is down (scripted outage)", p.Name)
		case p.Used >= p.RateLimit:
			reason = fmt.Sprintf("429 rate_limited: %s allows %d launches per window", p.Name, p.RateLimit)
		}
		if reason == "" {
			p.Used++
			cand.Stock--
			s.refresh(cand)
			node := fmt.Sprintf("%s-%s-n%02d", cand.ProviderID, cand.Region, cand.Stock+1)
			in.OfferID, in.ProviderID, in.Provider = cand.ID, cand.ProviderID, cand.Provider
			in.Count, in.Region, in.HourlyCost = cand.Count, cand.Region, cand.InstanceHr
			in.Placement = node
			in.Attempts = append(in.Attempts, Attempt{OfferID: cand.ID, ProviderID: cand.ProviderID, Provider: cand.Provider, Outcome: "accepted"})
			clock += 250
			in.Events = append(in.Events, Event{State: "provisioning", AtMS: clock, Note: fmt.Sprintf("%s allocating %dx %s in %s", cand.Provider, cand.Count, cand.GPU, cand.Region)})
			clock += p.BootMS
			in.Events = append(in.Events, Event{State: StateRunning, AtMS: clock, Note: fmt.Sprintf("node %s ready; job scheduled through the %s adapter", node, ad.Name())})
			in.State = StateRunning
			in.Renders = map[string]string{}
			for name, a := range adapters {
				in.Renders[name] = a.Render(job, *cand, node)
			}
			return *in, nil
		}
		in.Attempts = append(in.Attempts, Attempt{OfferID: cand.ID, ProviderID: cand.ProviderID, Provider: cand.Provider, Outcome: "failed", Reason: reason})
		clock += 350
		in.Events = append(in.Events, Event{State: "attempt_failed", AtMS: clock, Note: fmt.Sprintf("%s: %s", cand.Provider, reason)})
		if !req.Fallback {
			break
		}
		cand = s.nextBest(first.GPU, job.GPUs, tried)
		if cand != nil {
			clock += 150
			in.FellBack = true
			in.Events = append(in.Events, Event{State: "fallback", AtMS: clock, Note: fmt.Sprintf("falling back to %s at $%.2f per GPU-hour (next cheapest %s that fits)", cand.ID, cand.PriceHr, cand.GPU)})
		}
	}
	in.State = StateFailed
	in.Renders = map[string]string{}
	return *in, ErrNoCapacity
}

func (s *Store) nextBest(gpu string, need int, tried map[string]bool) *Offer {
	var c []*Offer
	for _, o := range s.Offers {
		if o.GPU == gpu && o.Count >= need && o.Stock > 0 && !tried[o.ProviderID] {
			c = append(c, o)
		}
	}
	if len(c) == 0 {
		return nil
	}
	sort.SliceStable(c, func(i, j int) bool {
		if c[i].PriceHr != c[j].PriceHr {
			return c[i].PriceHr < c[j].PriceHr
		}
		return c[i].ID < c[j].ID
	})
	return c[0]
}

func clientCommands(base, offerID string, j JobSpec, fallback bool) (string, string) {
	body := fmt.Sprintf(`{"offer_id":"%s","fallback":%t,"job":{"name":"%s","image":"%s","gpus":%d,"runtime":"%s"}}`, offerID, fallback, j.Name, j.Image, j.GPUs, j.Runtime)
	curl := fmt.Sprintf("curl -X POST %s/api/launch \\\n  -H 'Content-Type: application/json' \\\n  -d '%s'", base, body)
	cli := fmt.Sprintf("mkt launch --offer %s --runtime %s --gpus %d --image %s --name %s", offerID, j.Runtime, j.GPUs, j.Image, j.Name)
	if fallback {
		cli += " --fallback"
	}
	return curl, cli
}

func (s *Store) ListInstances() []Instance {
	s.mu.Lock()
	defer s.mu.Unlock()
	out := []Instance{}
	for _, in := range s.Instances {
		out = append(out, *in)
	}
	return out
}
