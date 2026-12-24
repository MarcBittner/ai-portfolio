// Package place chooses hosts for virtual machines on an invented fleet.
package place

import "fmt"

type Host struct {
	Name     string `json:"name"`
	Rack     string `json:"rack"`
	State    string `json:"state"` // active, maintenance
	CPULevel int    `json:"cpu_level"`
	Cores    int    `json:"cores"`
	MemGB    int    `json:"mem_gb"`
}

type VM struct {
	Name     string `json:"name"`
	Host     string `json:"host,omitempty"`
	VCPU     int    `json:"vcpu"`
	MemGB    int    `json:"mem_gb"`
	CPULevel int    `json:"cpu_level"`
	Group    string `json:"group,omitempty"` // members never share a host
}

type Fleet struct {
	Hosts []Host `json:"hosts"`
	VMs   []VM   `json:"vms"`
}

const (
	CPUOvercommit = 4
	ReservedMemGB = 8 // kept for the host OS and QEMU overhead
)

var shapes = []VM{
	{VCPU: 1, MemGB: 2}, {VCPU: 2, MemGB: 4}, {VCPU: 4, MemGB: 8}, {VCPU: 8, MemGB: 16},
	{VCPU: 4, MemGB: 32}, {VCPU: 16, MemGB: 32},
}

// Sample is deterministic so every visitor sees the same fleet.
func Sample() Fleet {
	f := Fleet{}
	for i := 1; i <= 12; i++ {
		h := Host{Name: fmt.Sprintf("host-%02d", i), Rack: fmt.Sprintf("rack-%c", 'a'+(i-1)/4), State: "active", CPULevel: 3, Cores: 32, MemGB: 256}
		if i%4 == 0 {
			h.CPULevel = 2
		}
		if i == 11 {
			h.State = "maintenance"
		}
		f.Hosts = append(f.Hosts, h)
	}
	seed := uint32(7)
	next := func(n int) int {
		seed = seed*1103515245 + 12345
		return int(seed>>16) % n
	}
	perHost := []int{14, 9, 6, 11, 8, 13, 5, 7, 12, 4, 0, 3}
	n := 0
	for i, count := range perHost {
		h := f.Hosts[i]
		for j := 0; j < count; j++ {
			v := shapes[next(len(shapes))]
			u := f.usage(h.Name)
			if u.VCPU+v.VCPU > h.Cores*CPUOvercommit || u.MemGB+v.MemGB > h.MemGB-ReservedMemGB {
				continue
			}
			n++
			v.Name, v.Host, v.CPULevel = fmt.Sprintf("vm-%03d", n), h.Name, 2
			if h.CPULevel == 3 && next(4) == 0 {
				v.CPULevel = 3
			}
			if j == 0 && i < 3 {
				v.Group = "db-replicas"
			}
			f.VMs = append(f.VMs, v)
		}
	}
	return f
}

type Usage struct {
	VCPU  int `json:"vcpu"`
	MemGB int `json:"mem_gb"`
}

func (f Fleet) usage(host string) Usage {
	var u Usage
	for _, v := range f.VMs {
		if v.Host == host {
			u.VCPU += v.VCPU
			u.MemGB += v.MemGB
		}
	}
	return u
}

func (f Fleet) Usage() map[string]Usage {
	m := map[string]Usage{}
	for _, h := range f.Hosts {
		m[h.Name] = f.usage(h.Name)
	}
	return m
}

func (f Fleet) Clone() Fleet {
	return Fleet{Hosts: append([]Host(nil), f.Hosts...), VMs: append([]VM(nil), f.VMs...)}
}
