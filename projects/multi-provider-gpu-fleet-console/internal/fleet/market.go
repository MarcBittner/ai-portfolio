package fleet

import (
	"fmt"
	"math"

	"multi-provider-gpu-fleet-console/internal/authz"
)

// Marketplace share of each rented hour.
const marketFee = 0.15

type Offer struct {
	ID      string `json:"id"`
	org     string
	Cluster string  `json:"cluster"`
	Node    string  `json:"node"`
	GPUs    int     `json:"gpus"`
	GPU     string  `json:"gpu"`
	Hours   int     `json:"hours"`
	Earns   float64 `json:"earns"`
	State   string  `json:"state"`
	Note    string  `json:"note"`
}

// SellIdle lists every sellable node. Restricted, busy, broken and soon-booked nodes are left alone.
func (w *World) SellIdle(p authz.Person) ([]Offer, error) {
	w.mu.Lock()
	defer w.mu.Unlock()
	if err := w.require(p, authz.SellIdle, "idle capacity"); err != nil {
		return nil, err
	}
	made := []Offer{}
	for _, c := range w.mine(p) {
		nodes, err := w.client(c).Nodes()
		if err != nil {
			return nil, err
		}
		for _, n := range nodes {
			state, hours, _ := eligibility(c, n, c.nodes[n.Metadata.Name])
			if state != "sellable" {
				continue
			}
			if err := w.client(c).SetLease(n.Metadata.Name, true); err != nil {
				return nil, err
			}
			o := &Offer{ID: fmt.Sprintf("offer-%d", len(w.offers)+1), org: p.Org, Cluster: c.ID, Node: n.Metadata.Name,
				GPUs: n.GPUs(), GPU: c.GPU, Hours: hours, State: "rented", Note: "taken by a simulated buyer, 15 minute recall notice",
				Earns: math.Round(float64(n.GPUs()*hours) * c.MarketRate * (1 - marketFee))}
			w.offers = append(w.offers, o)
			made = append(made, *o)
			w.record(p, "offer capacity", o.Node, fmt.Sprintf("listed for %d h", hours))
		}
	}
	if len(made) == 0 {
		return made, fmt.Errorf("%w: no idle node is eligible to sell", ErrConflict)
	}
	return made, nil
}

// Recall takes a node back from its buyer and returns it to the scheduler.
func (w *World) Recall(p authz.Person, id string) (Offer, error) {
	w.mu.Lock()
	defer w.mu.Unlock()
	return w.recall(p, id)
}

func (w *World) recall(p authz.Person, id string) (Offer, error) {
	for _, o := range w.offers {
		if o.ID != id || o.org != p.Org {
			continue
		}
		if err := w.require(p, authz.SellIdle, o.Node); err != nil {
			return Offer{}, err
		}
		if o.State != "rented" {
			return Offer{}, fmt.Errorf("%w: %s was already returned", ErrConflict, o.Node)
		}
		c, err := w.cluster(p, o.Cluster)
		if err != nil {
			return Offer{}, err
		}
		if err := w.client(c).SetLease(o.Node, false); err != nil {
			return Offer{}, err
		}
		o.State, o.Note = "returned", "buyer notified, checkpoint window passed, node back in your fleet (simulated)"
		w.record(p, "recall capacity", o.Node, "returned")
		return *o, nil
	}
	return Offer{}, fmt.Errorf("offer %q %w", id, ErrNotFound)
}
