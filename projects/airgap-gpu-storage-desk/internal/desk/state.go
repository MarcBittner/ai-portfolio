// Package desk rolls out storage to simulated child clusters and diagnoses slow volumes.
package desk

import (
	"errors"
	"fmt"
	"slices"
	"sort"
	"strings"
	"sync"
)

type Class struct {
	Name     string `json:"name"`
	Nconnect int    `json:"nconnect"`
}

type Claim struct {
	Name    string `json:"name"`
	Class   string `json:"class"`
	SizeGiB int    `json:"sizeGiB"`
	Access  string `json:"access"`
	Nodes   int    `json:"nodes"`
	// NeedMBps is what the job needs; PushMBps is what it sends when nothing stops it.
	NeedMBps int `json:"needMBps"`
	PushMBps int `json:"pushMBps"`
	QoSMBps  int `json:"qosMBps"`
}

type Manifest struct {
	MTU     int     `json:"mtu"`
	Classes []Class `json:"classes"`
	Claims  []Claim `json:"claims"`
}

func (m Manifest) clone() Manifest {
	m.Classes = slices.Clone(m.Classes)
	m.Claims = slices.Clone(m.Claims)
	return m
}

func (m Manifest) nconnect(class string) int {
	for _, c := range m.Classes {
		if c.Name == class {
			return c.Nconnect
		}
	}
	return 1
}

type Volume struct {
	Name     string `json:"name"`
	SizeGiB  int    `json:"sizeGiB"`
	Nconnect int    `json:"nconnect"`
	QoSMBps  int    `json:"qosMBps"`
	Nodes    int    `json:"nodes"`
	Exported bool   `json:"exported"`
}

type Cluster struct {
	Name      string   `json:"name"`
	About     string   `json:"about"`
	AirGapped bool     `json:"airGapped"`
	Array     string   `json:"array"`
	ArrayMBps int      `json:"arrayMBps"`
	Endpoint  string   `json:"endpoint"`
	CertNames []string `json:"certNames"`
	CATrusted bool     `json:"caTrusted"`
	Mirrored  []string `json:"mirrored"`

	Git       Manifest `json:"git"`
	Revision  int      `json:"revision"`
	History   []string `json:"history"`
	LiveMTU   int      `json:"liveMTU"`
	Volumes   []Volume `json:"volumes"`
	Snapshots []string `json:"snapshots"`
}

var Images = []string{"csi-driver", "csi-provisioner", "csi-attacher", "csi-resizer", "csi-snapshotter", "node-driver-registrar", "livenessprobe"}

type Desk struct {
	mu       sync.Mutex
	clusters []*Cluster
	calls    []string
}

func New() *Desk {
	d := &Desk{}
	d.Reset()
	return d
}

func (d *Desk) Reset() {
	d.mu.Lock()
	defer d.mu.Unlock()
	train := &Cluster{
		Name: "gpu-train", About: "bare-metal GPU training cluster", AirGapped: true,
		Array: "VAST-class NFS (simulated)", ArrayMBps: 20000,
		Endpoint: "nfs.gpu-train.internal", CertNames: []string{"array01.lab.internal"},
		Mirrored: []string{"csi-driver", "csi-provisioner", "csi-attacher", "node-driver-registrar", "livenessprobe"},
		Git: Manifest{MTU: 1500,
			Classes: []Class{{"nfs-dataset", 1}, {"nfs-shared", 8}},
			Claims: []Claim{
				{"train-shards", "nfs-dataset", 20480, "ReadOnlyMany", 8, 6000, 6000, 0},
				{"llm-checkpoints", "nfs-shared", 8192, "ReadWriteMany", 8, 8000, 8000, 0},
				{"preprocess-scratch", "nfs-shared", 4096, "ReadWriteMany", 8, 4000, 14000, 0},
			}},
		LiveMTU: 1500,
	}
	edge := &Cluster{
		Name: "edge-infer", About: "edge inference cluster", Array: "PowerScale-class NFS (simulated)", ArrayMBps: 8000,
		Endpoint: "nfs.edge-infer.internal", CertNames: []string{"nfs.edge-infer.internal"}, CATrusted: true,
		Mirrored: slices.Clone(Images),
		Git: Manifest{MTU: 9000,
			Classes: []Class{{"nfs-models", 8}},
			Claims:  []Claim{{"model-weights", "nfs-models", 2048, "ReadOnlyMany", 4, 2000, 2000, 0}}},
		LiveMTU: 9000,
	}
	d.clusters, d.calls = []*Cluster{train, edge}, nil
	for _, c := range d.clusters {
		c.Revision, c.History = 1, []string{"r1 initial manifest"}
		c.Volumes, c.Snapshots = []Volume{}, []string{}
	}
	d.apply(edge)
}

func (d *Desk) cluster(name string) (*Cluster, error) {
	for _, c := range d.clusters {
		if c.Name == name {
			return c, nil
		}
	}
	return nil, fmt.Errorf("no cluster %q", name)
}

type Check struct {
	ID     string `json:"id"`
	Title  string `json:"title"`
	OK     bool   `json:"ok"`
	Detail string `json:"detail"`
	Fix    string `json:"fix"`
}

func (c *Cluster) preflight() []Check {
	var missing []string
	for _, i := range Images {
		if !slices.Contains(c.Mirrored, i) {
			missing = append(missing, i)
		}
	}
	img := Check{ID: "images", Title: "Driver images in the registry this cluster can reach", OK: len(missing) == 0, Detail: fmt.Sprintf("%d of %d in Harbor", len(Images)-len(missing), len(Images)), Fix: "Mirror missing images"}
	if !img.OK {
		img.Detail += "; missing " + strings.Join(missing, ", ")
	}
	ca := Check{ID: "ca", Title: "Private CA trusted by every node", OK: c.CATrusted, Detail: "site CA is in the node trust bundle", Fix: "Add CA to node trust"}
	if !ca.OK {
		ca.Detail = "site CA is not in the node trust bundle: image pulls and array API calls would fail TLS"
	}
	cert := Check{ID: "cert", Title: "Array certificate matches the address the driver calls", OK: slices.Contains(c.CertNames, c.Endpoint), Fix: "Reissue array certificate"}
	cert.Detail = fmt.Sprintf("driver calls %s; certificate names %s", c.Endpoint, strings.Join(c.CertNames, ", "))
	return []Check{img, ca, cert}
}

func (c *Cluster) ready() bool {
	for _, k := range c.preflight() {
		if !k.OK {
			return false
		}
	}
	return true
}

func (d *Desk) Fix(cluster, check string) error {
	d.mu.Lock()
	defer d.mu.Unlock()
	c, err := d.cluster(cluster)
	if err != nil {
		return err
	}
	switch check {
	case "images":
		c.Mirrored = slices.Clone(Images)
	case "ca":
		c.CATrusted = true
	case "cert":
		if !slices.Contains(c.CertNames, c.Endpoint) {
			c.CertNames = append(slices.Clone(c.CertNames), c.Endpoint)
		}
	default:
		return fmt.Errorf("unknown check %q", check)
	}
	return nil
}

type Action struct {
	Call   string `json:"call"`
	Volume string `json:"volume"`
	Detail string `json:"detail"`
}

func (c *Cluster) volume(name string) *Volume {
	for i := range c.Volumes {
		if c.Volumes[i].Name == name {
			return &c.Volumes[i]
		}
	}
	return nil
}

// plan diffs the manifest against what is on the array and the nodes, never against what was last sent.
func (c *Cluster) plan() []Action {
	out := []Action{}
	if c.Git.MTU != c.LiveMTU {
		out = append(out, Action{"HostNetworkUpdate", "", fmt.Sprintf("storage NIC MTU %d to %d, one node at a time", c.LiveMTU, c.Git.MTU)})
	}
	for _, k := range c.Git.Claims {
		n := c.Git.nconnect(k.Class)
		v := c.volume(k.Name)
		if v == nil {
			out = append(out,
				Action{"CreateVolume", k.Name, fmt.Sprintf("%d GiB, %s", k.SizeGiB, k.Access)},
				Action{"ControllerPublishVolume", k.Name, fmt.Sprintf("%d nodes", k.Nodes)},
				Action{"NodeStageVolume", k.Name, fmt.Sprintf("nconnect=%d", n)},
				Action{"NodePublishVolume", k.Name, "mount into pods"})
			continue
		}
		if !v.Exported {
			out = append(out, Action{"ControllerPublishVolume", k.Name, "export is gone from the array; restore it"})
		}
		if k.SizeGiB > v.SizeGiB {
			out = append(out, Action{"ControllerExpandVolume", k.Name, fmt.Sprintf("%d to %d GiB", v.SizeGiB, k.SizeGiB)})
		}
		if n != v.Nconnect {
			out = append(out, Action{"NodeUnstageVolume", k.Name, "drain pods one node at a time"},
				Action{"NodeStageVolume", k.Name, fmt.Sprintf("nconnect=%d (was %d)", n, v.Nconnect)})
		}
		if k.QoSMBps != v.QoSMBps {
			out = append(out, Action{"ControllerModifyVolume", k.Name, fmt.Sprintf("bandwidth limit %d MB/s", k.QoSMBps)})
		}
	}
	return out
}

func (d *Desk) apply(c *Cluster) []Action {
	acts := c.plan()
	c.LiveMTU = c.Git.MTU
	for _, k := range c.Git.Claims {
		v := c.volume(k.Name)
		if v == nil {
			c.Volumes = append(c.Volumes, Volume{Name: k.Name})
			v = &c.Volumes[len(c.Volumes)-1]
		}
		v.SizeGiB, v.Nconnect, v.QoSMBps, v.Nodes, v.Exported = max(v.SizeGiB, k.SizeGiB), c.Git.nconnect(k.Class), k.QoSMBps, k.Nodes, true
	}
	for _, a := range acts {
		d.calls = append(d.calls, strings.TrimSpace(c.Name+"  "+a.Call+"  "+a.Volume+"  "+a.Detail))
	}
	if len(d.calls) > 60 {
		d.calls = d.calls[len(d.calls)-60:]
	}
	return acts
}

var ErrBlocked = errors.New("sync blocked: this cluster fails preflight")

func (d *Desk) Sync(cluster string) ([]Action, error) {
	d.mu.Lock()
	defer d.mu.Unlock()
	c, err := d.cluster(cluster)
	if err != nil {
		return nil, err
	}
	if !c.ready() {
		return nil, ErrBlocked
	}
	return d.apply(c), nil
}

func (d *Desk) Snapshot(cluster, name string) error {
	d.mu.Lock()
	defer d.mu.Unlock()
	c, err := d.cluster(cluster)
	if err != nil {
		return err
	}
	if c.volume(name) == nil {
		return fmt.Errorf("volume %q does not exist yet: sync first", name)
	}
	if len(c.Snapshots) >= 20 {
		return errors.New("snapshot limit reached: reset the demo")
	}
	id := fmt.Sprintf("%s-snap-%d", name, len(c.Snapshots)+1)
	c.Snapshots = append(c.Snapshots, id)
	d.calls = append(d.calls, c.Name+"  CreateSnapshot  "+name+"  "+id)
	return nil
}

// DropExport deletes an export behind the controller's back.
func (d *Desk) DropExport(cluster, name string) error {
	d.mu.Lock()
	defer d.mu.Unlock()
	c, err := d.cluster(cluster)
	if err != nil {
		return err
	}
	v := c.volume(name)
	if v == nil {
		return fmt.Errorf("volume %q does not exist yet: sync first", name)
	}
	v.Exported = false
	return nil
}

type Edit struct {
	MTU      int    `json:"mtu,omitempty"`
	Class    string `json:"class,omitempty"`
	Nconnect int    `json:"nconnect,omitempty"`
	Claim    string `json:"claim,omitempty"`
	QoSMBps  int    `json:"qosMBps,omitempty"`
	SizeGiB  int    `json:"sizeGiB,omitempty"`
}

// Commit changes the manifest only; nothing reaches the cluster until Sync.
func (d *Desk) Commit(cluster string, e Edit) error {
	d.mu.Lock()
	defer d.mu.Unlock()
	c, err := d.cluster(cluster)
	if err != nil {
		return err
	}
	m := c.Git.clone()
	var did []string
	if e.MTU != 0 {
		if e.MTU != 1500 && e.MTU != 9000 {
			return errors.New("mtu must be 1500 or 9000")
		}
		did = append(did, fmt.Sprintf("node MTU %d to %d", m.MTU, e.MTU))
		m.MTU = e.MTU
	}
	if e.Class != "" {
		i := slices.IndexFunc(m.Classes, func(k Class) bool { return k.Name == e.Class })
		if i < 0 || e.Nconnect < 1 || e.Nconnect > 16 {
			return errors.New("nconnect must be 1 to 16 on a known StorageClass")
		}
		did = append(did, fmt.Sprintf("%s nconnect %d to %d", e.Class, m.Classes[i].Nconnect, e.Nconnect))
		m.Classes[i].Nconnect = e.Nconnect
	}
	if e.Claim != "" {
		i := slices.IndexFunc(m.Claims, func(k Claim) bool { return k.Name == e.Claim })
		if i < 0 {
			return fmt.Errorf("no claim %q", e.Claim)
		}
		k := &m.Claims[i]
		if e.QoSMBps < 0 || e.QoSMBps > 100000 {
			return errors.New("bandwidth limit out of range")
		}
		if e.QoSMBps > 0 {
			did = append(did, fmt.Sprintf("%s limit %d MB/s", e.Claim, e.QoSMBps))
			k.QoSMBps = e.QoSMBps
		}
		if e.SizeGiB != 0 {
			if e.SizeGiB < k.SizeGiB || e.SizeGiB > 1<<20 {
				return errors.New("a volume can only grow, up to 1 PiB")
			}
			did = append(did, fmt.Sprintf("%s size %d to %d GiB", e.Claim, k.SizeGiB, e.SizeGiB))
			k.SizeGiB = e.SizeGiB
		}
	}
	if len(did) == 0 {
		return errors.New("nothing to change")
	}
	c.Git = m
	c.Revision++
	c.History = append(c.History, fmt.Sprintf("r%d %s", c.Revision, strings.Join(did, "; ")))
	if len(c.History) > 20 {
		c.History = c.History[len(c.History)-20:]
	}
	return nil
}

type View struct {
	Cluster
	Checks []Check   `json:"checks"`
	Ready  bool      `json:"ready"`
	Plan   []Action  `json:"plan"`
	Paths  []Path    `json:"paths"`
	Finds  []Finding `json:"findings"`
}

type State struct {
	Clusters []View   `json:"clusters"`
	Calls    []string `json:"calls"`
}

func (d *Desk) State() State {
	d.mu.Lock()
	defer d.mu.Unlock()
	s := State{Calls: append([]string{}, d.calls...)}
	for _, c := range d.clusters {
		v := View{Cluster: *c, Checks: c.preflight(), Ready: c.ready(), Plan: c.plan(), Paths: c.paths()}
		v.Git = c.Git.clone()
		v.History = slices.Clone(c.History)
		v.Volumes = slices.Clone(c.Volumes)
		v.Snapshots = slices.Clone(c.Snapshots)
		sort.Slice(v.Volumes, func(i, j int) bool { return v.Volumes[i].Name < v.Volumes[j].Name })
		v.Finds = c.diagnose(v.Paths)
		s.Clusters = append(s.Clusters, v)
	}
	return s
}
