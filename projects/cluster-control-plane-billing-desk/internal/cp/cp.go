package cp

import (
	"errors"
	"fmt"
	"sort"
	"strings"
)

var (
	ErrInvalid  = errors.New("invalid")
	ErrNotFound = errors.New("not found")
	ErrConflict = errors.New("conflict")
	ErrRefused  = errors.New("refused")
)

var nodesBySize = map[string]int{"small": 1, "medium": 3, "large": 6}

type Cluster struct {
	ID       string `json:"id"`
	Name     string `json:"name"`
	Region   string `json:"region"`
	Size     string `json:"size"`
	Nodes    int    `json:"nodes"`
	Status   string `json:"status"`
	Revision int    `json:"revision"`
}

type Event struct {
	Tick int    `json:"tick"`
	Kind string `json:"kind"`
	Text string `json:"text"`
}

type Plane struct {
	Tick     int
	clusters []*Cluster
	idem     map[string]idemEntry
	Events   []Event
	Promo    *Promotion
	Bill     *Billing
}

type idemEntry struct {
	body string
	id   string
}

func New() *Plane {
	p := &Plane{idem: map[string]idemEntry{}}
	p.Promo = newPromotion(p)
	p.Bill = newBilling(p)
	p.clusters = []*Cluster{
		{ID: "c-1", Name: "research-train", Region: "us-east-1", Size: "large", Nodes: 6, Status: "running", Revision: 1},
		{ID: "c-2", Name: "serving-prod", Region: "eu-west-1", Size: "medium", Nodes: 3, Status: "running", Revision: 1},
	}
	p.log("cluster", "seeded 2 running clusters")
	return p
}

func (p *Plane) log(kind, format string, a ...any) {
	p.Events = append(p.Events, Event{Tick: p.Tick, Kind: kind, Text: fmt.Sprintf(format, a...)})
	if len(p.Events) > 200 {
		p.Events = p.Events[len(p.Events)-200:]
	}
}

func (p *Plane) Clusters() []Cluster {
	out := make([]Cluster, len(p.clusters))
	for i, c := range p.clusters {
		out[i] = *c
	}
	return out
}

func (p *Plane) find(id string) *Cluster {
	for _, c := range p.clusters {
		if c.ID == id {
			return c
		}
	}
	return nil
}

func validName(n string) bool {
	if len(n) < 3 || len(n) > 32 {
		return false
	}
	for _, r := range n {
		if !(r >= 'a' && r <= 'z' || r >= '0' && r <= '9' || r == '-') {
			return false
		}
	}
	return !strings.HasPrefix(n, "-") && !strings.HasSuffix(n, "-")
}

var regions = map[string]bool{"us-east-1": true, "eu-west-1": true, "ap-southeast-2": true}

// CreateCluster replays the original result for a repeated key and body, and
// refuses the same key with a different body.
func (p *Plane) CreateCluster(key, name, region, size string) (Cluster, bool, error) {
	if key == "" {
		return Cluster{}, false, fmt.Errorf("%w: Idempotency-Key header required", ErrInvalid)
	}
	body := name + "|" + region + "|" + size
	if e, ok := p.idem[key]; ok {
		if e.body != body {
			return Cluster{}, false, fmt.Errorf("%w: key already used with a different request", ErrConflict)
		}
		return *p.find(e.id), true, nil
	}
	if !validName(name) {
		return Cluster{}, false, fmt.Errorf("%w: name must be 3-32 chars of a-z, 0-9, dash", ErrInvalid)
	}
	if !regions[region] {
		return Cluster{}, false, fmt.Errorf("%w: unknown region %q", ErrInvalid, region)
	}
	if nodesBySize[size] == 0 {
		return Cluster{}, false, fmt.Errorf("%w: size must be small, medium or large", ErrInvalid)
	}
	for _, c := range p.clusters {
		if c.Name == name {
			return Cluster{}, false, fmt.Errorf("%w: name %q is taken", ErrConflict, name)
		}
	}
	if len(p.clusters) >= 12 {
		return Cluster{}, false, fmt.Errorf("%w: cluster limit of 12 reached", ErrRefused)
	}
	c := &Cluster{ID: fmt.Sprintf("c-%d", len(p.clusters)+1), Name: name, Region: region, Size: size, Nodes: nodesBySize[size], Status: "provisioning", Revision: 1}
	p.clusters = append(p.clusters, c)
	p.idem[key] = idemEntry{body: body, id: c.ID}
	p.log("cluster", "%s created in %s (%s), provisioning", c.Name, region, size)
	return *c, false, nil
}

func (p *Plane) Resize(id, size string) (Cluster, error) {
	c := p.find(id)
	if c == nil {
		return Cluster{}, ErrNotFound
	}
	if nodesBySize[size] == 0 {
		return Cluster{}, fmt.Errorf("%w: size must be small, medium or large", ErrInvalid)
	}
	if c.Status != "running" {
		return Cluster{}, fmt.Errorf("%w: %s is %s; resize needs running", ErrRefused, c.Name, c.Status)
	}
	if c.Size == size {
		return *c, nil
	}
	c.Size, c.Nodes = size, nodesBySize[size]
	c.Revision++
	p.log("cluster", "%s resized to %s (%d nodes), config revision %d", c.Name, size, c.Nodes, c.Revision)
	return *c, nil
}

// Advance moves the simulated clock one hour. Metering is emitted for clusters
// that were running during the hour, before provisioning ones come up.
func (p *Plane) Advance() {
	p.Tick++
	p.Bill.emitHour(p.Tick)
	for _, c := range p.clusters {
		if c.Status == "provisioning" {
			c.Status = "running"
			p.log("cluster", "%s is running", c.Name)
		}
	}
	p.Promo.advance()
}

func (p *Plane) running() []*Cluster {
	var out []*Cluster
	for _, c := range p.clusters {
		if c.Status == "running" {
			out = append(out, c)
		}
	}
	sort.Slice(out, func(i, j int) bool { return out[i].ID < out[j].ID })
	return out
}
