// Package fleet joins clusters from several providers into one view per organization.
package fleet

import (
	"errors"
	"fmt"
	"sync"
	"time"

	"multi-silicon-gpu-cloud-console/internal/authz"
	"multi-silicon-gpu-cloud-console/internal/kube"
)

const (
	GPUsPerNode  = 8
	HistoryHours = 168
	idleUtil     = 5.0
)

var (
	ErrNotFound  = errors.New("not found")
	ErrForbidden = errors.New("not allowed")
	ErrConflict  = errors.New("not possible right now")
)

type Cluster struct {
	ID         string  `json:"id"`
	Org        string  `json:"-"`
	Provider   string  `json:"provider"`
	Region     string  `json:"region"`
	GPU        string  `json:"gpu"`
	PaidRate   float64 `json:"paidRate"`
	MarketRate float64 `json:"marketRate"`
	// Restricted clusters hold data that must not share hardware with a marketplace buyer.
	Restricted bool `json:"restricted"`

	api   *kube.APIServer
	nodes map[string]*nodeInfo
}

type nodeInfo struct {
	Job        string
	Team       string
	ReservedIn int // hours until a booked job needs the node; 0 = no booking
	Util       [HistoryHours]float64
}

type Dataset struct {
	Name     string   `json:"name"`
	TB       float64  `json:"tb"`
	Replicas []string `json:"replicas"`
	// OnlyOn pins the data to one cluster.
	OnlyOn string `json:"onlyOn,omitempty"`
}

type Audit struct {
	At     string `json:"at"`
	Who    string `json:"who"`
	Org    string `json:"-"`
	Action string `json:"action"`
	Target string `json:"target"`
	Result string `json:"result"`
}

type orgCall struct {
	org  string
	call kube.Call
}

// World is one visitor's private copy of the demo.
type World struct {
	mu       sync.Mutex
	clusters []*Cluster
	datasets map[string][]Dataset
	offers   []*Offer
	jobs     []Job
	audit    []Audit
	calls    []orgCall
	raw      []RawAlert
	handled  map[string]bool
}

func makeNode(name, gpu string) kube.Node {
	var n kube.Node
	n.Metadata = kube.Meta{Name: name, Labels: map[string]string{kube.GPULabel: gpu}}
	n.Status.Allocatable = map[string]string{kube.GPUResource: fmt.Sprint(GPUsPerNode)}
	n.Status.Conditions = []kube.Condition{{Type: "Ready", Status: "True"}}
	return n
}

type nodeSeed struct {
	job, team  string
	idleFor    int // hours the node has been idle, when it has no job
	reservedIn int
	notReady   bool
}

func (w *World) add(c Cluster, seeds []nodeSeed) {
	var nodes []kube.Node
	c.nodes = map[string]*nodeInfo{}
	for i, s := range seeds {
		name := fmt.Sprintf("%s-n%d", c.ID, i+1)
		n := makeNode(name, c.GPU)
		if s.notReady {
			n.Status.Conditions[0] = kube.Condition{Type: "Ready", Status: "False", Reason: "GPUUnavailable"}
		}
		nodes = append(nodes, n)
		info := &nodeInfo{Job: s.job, Team: s.team, ReservedIn: s.reservedIn}
		for h := 0; h < HistoryHours; h++ { // h = hours ago
			busy := float64(68 + (h*7+i*13)%27)
			quiet := float64((h*3+i)%4) * 0.6
			switch {
			case s.job == "" && h < s.idleFor:
				info.Util[h] = quiet
			case s.job == "" && (h/24+i)%3 == 0:
				info.Util[h] = quiet
			case s.job != "" && h >= 6 && (h+i*5)%41 < 6:
				info.Util[h] = quiet
			default:
				info.Util[h] = busy
			}
		}
		if s.job == "eval-sweep" {
			for h := 0; h < 5; h++ {
				info.Util[h] = 0.4
			}
		}
		c.nodes[name] = info
	}
	c.api = kube.NewAPIServer(nodes)
	w.clusters = append(w.clusters, &c)
}

func New() *World {
	w := &World{handled: map[string]bool{}}
	busy := func(job, team string) nodeSeed { return nodeSeed{job: job, team: team} }

	w.add(Cluster{ID: "marketplace-east", Org: "helix", Provider: "Marketplace capacity", Region: "us-east", GPU: "H100", PaidRate: 2.40, MarketRate: 2.10},
		[]nodeSeed{busy("pretrain-7b", "pretraining"), busy("pretrain-7b", "pretraining"), busy("pretrain-7b", "pretraining"), busy("eval-sweep", "evals"),
			busy("serve-api", "inference"), busy("serve-api", "inference"), {idleFor: 31}, {idleFor: 54}})
	w.add(Cluster{ID: "hyperscaler-central", Org: "helix", Provider: "Large cloud provider", Region: "us-central", GPU: "H100", PaidRate: 3.90, MarketRate: 2.10},
		[]nodeSeed{busy("asr-finetune", "speech"), {idleFor: 40}, {idleFor: 2, notReady: true}, {idleFor: 72}})
	w.add(Cluster{ID: "neocloud-eu", Org: "helix", Provider: "Specialist GPU cloud", Region: "eu-west", GPU: "A100", PaidRate: 1.60, MarketRate: 1.15},
		[]nodeSeed{busy("embed-backfill", "inference"), busy("embed-backfill", "inference"), {idleFor: 19, reservedIn: 30}, {idleFor: 90}})
	w.add(Cluster{ID: "lab-onprem", Org: "helix", Provider: "Your own site", Region: "basement rack", GPU: "A100", PaidRate: 0.90, MarketRate: 1.15, Restricted: true},
		[]nodeSeed{busy("clinic-asr", "speech"), {idleFor: 26}})
	w.add(Cluster{ID: "quartz-serving", Org: "quartz", Provider: "Specialist GPU cloud", Region: "us-west", GPU: "MI300X", PaidRate: 2.60, MarketRate: 2.10},
		[]nodeSeed{busy("chat-serving", "serving"), {idleFor: 12}})

	w.datasets = map[string][]Dataset{
		"helix": {
			{Name: "speech-corpus", TB: 40, Replicas: []string{"hyperscaler-central"}},
			{Name: "web-text", TB: 120, Replicas: []string{"marketplace-east", "neocloud-eu"}},
			{Name: "clinic-audio", TB: 6, Replicas: []string{"lab-onprem"}, OnlyOn: "lab-onprem"},
		},
		"quartz": {{Name: "chat-logs", TB: 9, Replicas: []string{"quartz-serving"}}},
	}
	w.raw = seedAlerts()
	return w
}

func (w *World) record(p authz.Person, action, target, result string) {
	w.audit = append([]Audit{{At: time.Now().UTC().Format("15:04:05"), Who: p.Name, Org: p.Org, Action: action, Target: target, Result: result}}, w.audit...)
	if len(w.audit) > 60 {
		w.audit = w.audit[:60]
	}
}

// Every read and write of a cluster goes through here, so another org's cluster looks like it does not exist.
func (w *World) cluster(p authz.Person, id string) (*Cluster, error) {
	for _, c := range w.clusters {
		if c.ID == id && c.Org == p.Org {
			return c, nil
		}
	}
	return nil, fmt.Errorf("cluster %q %w", id, ErrNotFound)
}

func (w *World) mine(p authz.Person) []*Cluster {
	var out []*Cluster
	for _, c := range w.clusters {
		if c.Org == p.Org {
			out = append(out, c)
		}
	}
	return out
}

func (w *World) require(p authz.Person, a authz.Action, target string) error {
	if authz.Allowed(p, a) {
		return nil
	}
	w.record(p, string(a), target, "refused: role")
	return fmt.Errorf("%w: your role cannot %s", ErrForbidden, a)
}

func (w *World) client(c *Cluster) kube.Client {
	return kube.Client{Cluster: c.ID, Server: c.api, Record: func(call kube.Call) {
		w.calls = append([]orgCall{{c.Org, call}}, w.calls...)
		if len(w.calls) > 30 {
			w.calls = w.calls[:30]
		}
	}}
}

// Open is the direct read of one cluster by id.
func (w *World) Open(p authz.Person, id string) (ClusterView, error) {
	w.mu.Lock()
	defer w.mu.Unlock()
	c, err := w.cluster(p, id)
	if err != nil {
		w.record(p, "open cluster", id, "refused: not found in your organization")
		return ClusterView{}, err
	}
	w.record(p, "open cluster", id, "ok")
	return w.view(p, c)
}
