package netplan

import (
	"encoding/binary"
	"fmt"
	"math/bits"
	"net/netip"
	"regexp"
	"strings"
)

type cloud struct {
	Reserved int
	MinBits  int
	MaxBits  int
}

// Clouds holds what each provider takes out of a subnet and the smallest subnet it accepts.
var Clouds = map[string]cloud{
	"aws":   {Reserved: 5, MinBits: 28, MaxBits: 16},
	"azure": {Reserved: 5, MinBits: 29, MaxBits: 8},
	"gcp":   {Reserved: 4, MinBits: 29, MaxBits: 8},
}

var (
	NodePool = netip.MustParsePrefix("10.0.0.0/8")
	PodPool  = netip.MustParsePrefix("100.64.0.0/10")
)

// Request asks for the address space of one new cluster.
type Request struct {
	Name        string `json:"name"`
	Cloud       string `json:"cloud"`
	Nodes       int    `json:"nodes"`
	PodsPerNode int    `json:"pods_per_node"`
	Growth      int    `json:"growth_percent"`
}

// Plan is the allocation and the reasoning behind it.
type Plan struct {
	Network   Network  `json:"network"`
	Line      string   `json:"line"`
	Why       []string `json:"why"`
	Terraform string   `json:"terraform"`
}

var nameRe = regexp.MustCompile(`^[a-z][a-z0-9-]{1,30}$`)

// Allocate picks the first free aligned block in each pool.
func Allocate(req Request, fleet []Network) (Plan, error) {
	c, ok := Clouds[req.Cloud]
	switch {
	case !nameRe.MatchString(req.Name):
		return Plan{}, fmt.Errorf("name: 2 to 31 lower-case letters, digits or dashes, starting with a letter")
	case !ok:
		return Plan{}, fmt.Errorf("cloud: use aws, azure or gcp")
	case req.Nodes < 1 || req.Nodes > 4000:
		return Plan{}, fmt.Errorf("nodes: 1 to 4000")
	case req.PodsPerNode < 8 || req.PodsPerNode > 250:
		return Plan{}, fmt.Errorf("pods_per_node: 8 to 250")
	case req.Growth < 0 || req.Growth > 300:
		return Plan{}, fmt.Errorf("growth_percent: 0 to 300")
	}
	var used []netip.Prefix
	for _, n := range fleet {
		if n.Name == req.Name {
			return Plan{}, fmt.Errorf("name: %s is already in the list", req.Name)
		}
		used = append(used, n.Nodes)
		if n.Pods.IsValid() {
			used = append(used, n.Pods)
		}
	}
	grown := req.Nodes + (req.Nodes*req.Growth+99)/100
	nodeBits := min(32-ceilLog2(grown+c.Reserved), c.MinBits)
	if nodeBits < c.MaxBits {
		return Plan{}, fmt.Errorf("nodes: a /%d subnet is larger than %s allows", nodeBits, req.Cloud)
	}
	perNode := 32 - ceilLog2(2*req.PodsPerNode)
	podBits := perNode - ceilLog2(grown)
	if podBits < PodPool.Bits() {
		return Plan{}, fmt.Errorf("pods_per_node: %d nodes with a /%d each need more than the whole pod pool %s", grown, perNode, PodPool)
	}
	nodes, err := firstFree(NodePool, nodeBits, used)
	if err != nil {
		return Plan{}, fmt.Errorf("nodes: %w", err)
	}
	pods, err := firstFree(PodPool, podBits, used)
	if err != nil {
		return Plan{}, fmt.Errorf("pods_per_node: %w", err)
	}
	n := Network{Name: req.Name, Cloud: req.Cloud, Nodes: nodes, Pods: pods, Peers: []string{}}
	p := Plan{Network: n, Line: fmt.Sprintf("%s %s %s %s", n.Name, n.Cloud, n.Nodes, n.Pods)}
	p.Why = []string{
		fmt.Sprintf("%d nodes plus %d%% growth is %d; %s keeps %d addresses of every subnet for itself", req.Nodes, req.Growth, grown, req.Cloud, c.Reserved),
		fmt.Sprintf("node subnet /%d: %d usable addresses", nodeBits, (1<<(32-nodeBits))-c.Reserved),
		fmt.Sprintf("each node gets a /%d of pod addresses (%d for at most %d pods, so addresses are not reused at once)", perNode, 1<<(32-perNode), req.PodsPerNode),
		fmt.Sprintf("pod range /%d: room for %d nodes", podBits, 1<<(perNode-podBits)),
		fmt.Sprintf("first free aligned blocks: %s from %s, %s from %s", nodes, NodePool, pods, PodPool),
	}
	p.Terraform = terraform(n)
	return p, nil
}

func ceilLog2(n int) int {
	if n <= 1 {
		return 0
	}
	return bits.Len(uint(n - 1))
}

func span(p netip.Prefix) (uint32, uint32) {
	a := p.Addr().As4()
	first := binary.BigEndian.Uint32(a[:])
	return first, first + uint32(uint64(1)<<(32-p.Bits())-1)
}

func firstFree(pool netip.Prefix, size int, used []netip.Prefix) (netip.Prefix, error) {
	lo, hi := span(pool)
	step := uint64(1) << (32 - size)
	for at := uint64(lo); at+step-1 <= uint64(hi); {
		var b [4]byte
		binary.BigEndian.PutUint32(b[:], uint32(at))
		p := netip.PrefixFrom(netip.AddrFrom4(b), size)
		next := at
		for _, u := range used {
			if u.Overlaps(p) {
				_, end := span(u)
				next = max(next, (uint64(end)/step+1)*step)
			}
		}
		if next == at {
			return p, nil
		}
		at = next
	}
	return netip.Prefix{}, fmt.Errorf("no free /%d left in %s", size, pool)
}

func terraform(n Network) string {
	id := strings.ReplaceAll(n.Name, "-", "_")
	switch n.Cloud {
	case "aws":
		return fmt.Sprintf(`resource "aws_vpc" "%[1]s" {
  cidr_block = "%[3]s"
  tags       = { Name = "%[2]s" }
}

resource "aws_vpc_ipv4_cidr_block_association" "%[1]s_pods" {
  vpc_id     = aws_vpc.%[1]s.id
  cidr_block = "%[4]s"
}

resource "aws_subnet" "%[1]s_nodes" {
  vpc_id     = aws_vpc.%[1]s.id
  cidr_block = "%[3]s"
}
`, id, n.Name, n.Nodes, n.Pods)
	case "azure":
		return fmt.Sprintf(`resource "azurerm_virtual_network" "%[1]s" {
  name                = "%[2]s"
  address_space       = ["%[3]s"]
  location            = var.location
  resource_group_name = var.resource_group
}

resource "azurerm_subnet" "%[1]s_nodes" {
  name                 = "nodes"
  virtual_network_name = azurerm_virtual_network.%[1]s.name
  resource_group_name  = var.resource_group
  address_prefixes     = ["%[3]s"]
}

# overlay pod range, given to the cluster and not to the virtual network
locals {
  %[1]s_pod_cidr = "%[4]s"
}
`, id, n.Name, n.Nodes, n.Pods)
	default:
		return fmt.Sprintf(`resource "google_compute_network" "%[1]s" {
  name                    = "%[2]s"
  auto_create_subnetworks = false
}

resource "google_compute_subnetwork" "%[1]s_nodes" {
  name          = "%[2]s-nodes"
  network       = google_compute_network.%[1]s.id
  region        = var.region
  ip_cidr_range = "%[3]s"
  secondary_ip_range {
    range_name    = "pods"
    ip_cidr_range = "%[4]s"
  }
}
`, id, n.Name, n.Nodes, n.Pods)
	}
}
