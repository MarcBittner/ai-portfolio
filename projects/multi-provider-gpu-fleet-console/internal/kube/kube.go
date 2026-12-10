// Package kube is a small client for the parts of the Kubernetes API the fleet uses,
// plus an in-memory API server that speaks the same wire shapes.
package kube

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"sort"
	"strconv"
	"strings"
	"sync"
)

const (
	GPUResource = "nvidia.com/gpu"
	GPULabel    = "nvidia.com/gpu.product"
	LeaseTaint  = "fleet.example/marketplace-lease"
)

type Meta struct {
	Name   string            `json:"name"`
	Labels map[string]string `json:"labels,omitempty"`
}

type Taint struct {
	Key    string `json:"key"`
	Effect string `json:"effect"`
}

type Condition struct {
	Type   string `json:"type"`
	Status string `json:"status"`
	Reason string `json:"reason,omitempty"`
}

type Node struct {
	Metadata Meta `json:"metadata"`
	Spec     struct {
		Unschedulable bool    `json:"unschedulable"`
		Taints        []Taint `json:"taints"`
	} `json:"spec"`
	Status struct {
		Allocatable map[string]string `json:"allocatable"`
		Conditions  []Condition       `json:"conditions"`
	} `json:"status"`
}

func (n Node) GPUs() int {
	v, _ := strconv.Atoi(n.Status.Allocatable[GPUResource])
	return v
}

func (n Node) Ready() bool {
	for _, c := range n.Status.Conditions {
		if c.Type == "Ready" {
			return c.Status == "True"
		}
	}
	return false
}

func (n Node) Leased() bool {
	for _, t := range n.Spec.Taints {
		if t.Key == LeaseTaint {
			return true
		}
	}
	return false
}

type NodeList struct {
	Items []Node `json:"items"`
}

type Job struct {
	APIVersion string `json:"apiVersion"`
	Kind       string `json:"kind"`
	Metadata   Meta   `json:"metadata"`
	Spec       struct {
		Parallelism int `json:"parallelism"`
		Template    struct {
			Spec struct {
				NodeSelector map[string]string `json:"nodeSelector"`
				Containers   []Container       `json:"containers"`
			} `json:"spec"`
		} `json:"template"`
	} `json:"spec"`
}

type Container struct {
	Name      string `json:"name"`
	Image     string `json:"image"`
	Resources struct {
		Limits map[string]string `json:"limits"`
	} `json:"resources"`
}

// APIServer is an in-memory cluster behind the Kubernetes REST paths.
type APIServer struct {
	mu    sync.Mutex
	nodes map[string]*Node
	jobs  map[string]Job
}

func NewAPIServer(nodes []Node) *APIServer {
	s := &APIServer{nodes: map[string]*Node{}, jobs: map[string]Job{}}
	for i := range nodes {
		n := nodes[i]
		s.nodes[n.Metadata.Name] = &n
	}
	return s
}

const jobsPath = "/apis/batch/v1/namespaces/default/jobs"

func (s *APIServer) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	s.mu.Lock()
	defer s.mu.Unlock()
	reply := func(code int, v any) {
		w.Header().Set("content-type", "application/json")
		w.WriteHeader(code)
		_ = json.NewEncoder(w).Encode(v)
	}
	fail := func(code int, msg string) {
		reply(code, map[string]any{"kind": "Status", "message": msg, "code": code})
	}
	switch {
	case r.Method == "GET" && r.URL.Path == "/api/v1/nodes":
		var l NodeList
		for _, n := range s.nodes {
			l.Items = append(l.Items, *n)
		}
		sort.Slice(l.Items, func(i, j int) bool { return l.Items[i].Metadata.Name < l.Items[j].Metadata.Name })
		reply(200, l)
	case r.Method == "PATCH" && strings.HasPrefix(r.URL.Path, "/api/v1/nodes/"):
		n, ok := s.nodes[strings.TrimPrefix(r.URL.Path, "/api/v1/nodes/")]
		if !ok {
			fail(404, "node not found")
			return
		}
		var p struct {
			Spec struct {
				Unschedulable *bool    `json:"unschedulable"`
				Taints        *[]Taint `json:"taints"`
			} `json:"spec"`
		}
		if err := json.NewDecoder(r.Body).Decode(&p); err != nil {
			fail(400, "bad patch")
			return
		}
		if p.Spec.Unschedulable != nil {
			n.Spec.Unschedulable = *p.Spec.Unschedulable
		}
		if p.Spec.Taints != nil {
			n.Spec.Taints = *p.Spec.Taints
		}
		reply(200, n)
	case r.Method == "POST" && r.URL.Path == jobsPath:
		var j Job
		if err := json.NewDecoder(r.Body).Decode(&j); err != nil || j.Metadata.Name == "" {
			fail(400, "bad job")
			return
		}
		if _, dup := s.jobs[j.Metadata.Name]; dup {
			fail(409, "job already exists")
			return
		}
		s.jobs[j.Metadata.Name] = j
		reply(201, j)
	default:
		fail(404, "not found")
	}
}

// Call is one request the fleet backend sent to a cluster.
type Call struct {
	Cluster string `json:"cluster"`
	Method  string `json:"method"`
	Path    string `json:"path"`
	Body    string `json:"body,omitempty"`
	Status  int    `json:"status"`
}

// Client talks to one cluster over HTTP semantics; the handler is served in process.
type Client struct {
	Cluster string
	Server  http.Handler
	Record  func(Call)
}

func (c Client) do(method, path, contentType string, in, out any) error {
	var body []byte
	if in != nil {
		var err error
		if body, err = json.Marshal(in); err != nil {
			return err
		}
	}
	req := httptest.NewRequest(method, path, bytes.NewReader(body))
	if contentType != "" {
		req.Header.Set("content-type", contentType)
	}
	rec := httptest.NewRecorder()
	c.Server.ServeHTTP(rec, req)
	res := rec.Result()
	if c.Record != nil && method != "GET" {
		c.Record(Call{Cluster: c.Cluster, Method: method, Path: path, Body: string(body), Status: res.StatusCode})
	}
	data, err := io.ReadAll(res.Body)
	if err != nil {
		return err
	}
	if res.StatusCode >= 300 {
		return fmt.Errorf("%s %s on %s: %d %s", method, path, c.Cluster, res.StatusCode, strings.TrimSpace(string(data)))
	}
	if out != nil {
		return json.Unmarshal(data, out)
	}
	return nil
}

func (c Client) Nodes() ([]Node, error) {
	var l NodeList
	err := c.do("GET", "/api/v1/nodes", "", nil, &l)
	return l.Items, err
}

// SetLease cordons and taints a node for a marketplace tenant, or clears both.
func (c Client) SetLease(node string, leased bool) error {
	taints := []Taint{}
	if leased {
		taints = []Taint{{Key: LeaseTaint, Effect: "NoSchedule"}}
	}
	return c.do("PATCH", "/api/v1/nodes/"+node, "application/merge-patch+json",
		map[string]any{"spec": map[string]any{"unschedulable": leased, "taints": taints}}, nil)
}

func (c Client) Cordon(node string) error {
	return c.do("PATCH", "/api/v1/nodes/"+node, "application/merge-patch+json",
		map[string]any{"spec": map[string]any{"unschedulable": true}}, nil)
}

func (c Client) CreateJob(name, product string, gpusPerNode, nodes int) error {
	var j Job
	j.APIVersion, j.Kind, j.Metadata.Name = "batch/v1", "Job", name
	j.Spec.Parallelism = nodes
	j.Spec.Template.Spec.NodeSelector = map[string]string{GPULabel: product}
	ct := Container{Name: "train", Image: "registry.example/train:latest"}
	ct.Resources.Limits = map[string]string{GPUResource: strconv.Itoa(gpusPerNode)}
	j.Spec.Template.Spec.Containers = []Container{ct}
	return c.do("POST", jobsPath, "application/json", j, nil)
}
