// Package cp is the control-plane core: clusters, release promotion and usage billing.
package cp

import (
	"fmt"
	"regexp"
	"sync"
)

const maxClustersPerTenant = 4

var nameRe = regexp.MustCompile(`^[a-z][a-z0-9-]{2,23}$`)

var Regions = map[string][]string{
	"aws":   {"us-east-1", "eu-west-1", "ap-southeast-2"},
	"gcp":   {"us-central1", "europe-west4"},
	"azure": {"eastus2", "westeurope"},
}

var Sizes = map[string]int{"small": 3, "medium": 6, "large": 12}

type Cluster struct {
	ID      string `json:"id"`
	Tenant  string `json:"tenant"`
	Name    string `json:"name"`
	Cloud   string `json:"cloud"`
	Region  string `json:"region"`
	Size    string `json:"size"`
	Nodes   int    `json:"nodes"`
	State   string `json:"state"`
	Env     string `json:"env"`
	Freight string `json:"freight"`
	QPS     int    `json:"qps"`
	P99     int    `json:"p99Ms"`
	StoreGB int    `json:"storageGb"`
	wait    int
}

type Audit struct {
	Seq    int    `json:"seq"`
	Actor  string `json:"actor"`
	Action string `json:"action"`
	Detail string `json:"detail"`
}

type World struct {
	mu       sync.Mutex
	Tick     int
	seq      int
	Clusters []*Cluster
	Stages   []*Stage
	Freights []*Freight
	Audit    []Audit
	meter    *Meter
}

func NewWorld() *World {
	w := &World{}
	w.Stages, w.Freights = seedRelease()
	w.meter = newMeter()
	w.addReady("acme-research", "acme-search", "aws", "us-east-1", "medium", "prod")
	w.addReady("acme-research", "acme-staging", "aws", "us-east-1", "small", "pre-prod")
	w.addReady("northwind-labs", "nw-video-index", "gcp", "us-central1", "large", "prod")
	return w
}

func (w *World) log(actor, action, detail string) {
	w.Audit = append(w.Audit, Audit{Seq: len(w.Audit) + 1, Actor: actor, Action: action, Detail: detail})
}

func (w *World) stage(name string) *Stage {
	for _, s := range w.Stages {
		if s.Name == name {
			return s
		}
	}
	return nil
}

func (w *World) addReady(tenant, name, cloud, region, size, env string) *Cluster {
	w.seq++
	c := &Cluster{ID: fmt.Sprintf("cl-%03d", w.seq), Tenant: tenant, Name: name, Cloud: cloud, Region: region, Size: size, Nodes: Sizes[size], State: "ready", Env: env, Freight: w.stage(env).Current}
	w.Clusters = append(w.Clusters, c)
	w.observe(c)
	return c
}

func (w *World) observe(c *Cluster) {
	if c.State != "ready" {
		c.QPS, c.P99 = 0, 0
		return
	}
	h := 0
	for _, r := range c.ID {
		h = h*31 + int(r)
	}
	c.QPS = 400 + (h+w.Tick*37)%300*c.Nodes/3
	c.P99 = 40 + (h+w.Tick*11)%30
	c.StoreGB = 200*c.Nodes + (h+w.Tick*5)%40
}

// Create validates a request and starts provisioning; the reconcile loop in Advance finishes it.
func (w *World) Create(tenant, name, cloud, region, size, env string) (*Cluster, error) {
	w.mu.Lock()
	defer w.mu.Unlock()
	if !nameRe.MatchString(name) {
		return nil, fmt.Errorf("name must be 3-24 lowercase letters, digits or dashes, starting with a letter")
	}
	regions, ok := Regions[cloud]
	if !ok {
		return nil, fmt.Errorf("unknown cloud %q", cloud)
	}
	found := false
	for _, r := range regions {
		found = found || r == region
	}
	if !found {
		return nil, fmt.Errorf("region %s does not exist on %s", region, cloud)
	}
	if _, ok := Sizes[size]; !ok {
		return nil, fmt.Errorf("unknown size %q", size)
	}
	if w.stage(env) == nil {
		return nil, fmt.Errorf("unknown environment %q", env)
	}
	n := 0
	for _, c := range w.Clusters {
		if c.Tenant == tenant {
			n++
			if c.Name == name {
				return nil, fmt.Errorf("a cluster named %s already exists for this tenant", name)
			}
		}
	}
	if n >= maxClustersPerTenant {
		return nil, fmt.Errorf("quota: %s already has %d clusters", tenant, n)
	}
	w.seq++
	c := &Cluster{ID: fmt.Sprintf("cl-%03d", w.seq), Tenant: tenant, Name: name, Cloud: cloud, Region: region, Size: size, Nodes: Sizes[size], State: "provisioning", Env: env, Freight: w.stage(env).Current, wait: 2}
	w.Clusters = append(w.Clusters, c)
	w.log(tenant, "cluster.create", fmt.Sprintf("%s on %s/%s, %d nodes, env %s", name, cloud, region, c.Nodes, env))
	return c, nil
}

func (w *World) Resize(id, size string) error {
	w.mu.Lock()
	defer w.mu.Unlock()
	n, ok := Sizes[size]
	if !ok {
		return fmt.Errorf("unknown size %q", size)
	}
	for _, c := range w.Clusters {
		if c.ID == id {
			if c.State != "ready" {
				return fmt.Errorf("%s is %s; resize needs a ready cluster", c.Name, c.State)
			}
			c.Size, c.Nodes, c.State, c.wait = size, n, "updating", 1
			w.log(c.Tenant, "cluster.resize", fmt.Sprintf("%s to %s (%d nodes)", c.Name, size, n))
			return nil
		}
	}
	return fmt.Errorf("no cluster %s", id)
}

// Advance runs one reconcile step: unfinished clusters move toward ready, ready ones are observed again.
func (w *World) Advance() {
	w.mu.Lock()
	defer w.mu.Unlock()
	w.Tick++
	for _, c := range w.Clusters {
		if c.wait > 0 {
			c.wait--
			if c.wait == 0 {
				c.State = "ready"
				w.log("reconciler", "cluster.ready", c.Name)
			}
		}
		w.observe(c)
	}
}
