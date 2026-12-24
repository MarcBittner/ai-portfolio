package fleet

import "fmt"

type Gate struct {
	Name  string `json:"name"`
	Check string `json:"check"`
}

// Gates is the path from a racked node to one that takes customer work.
var Gates = []Gate{
	{"inventory", "BMC answers and the serial number matches the order"},
	{"image", "network boot installs the pinned OS, driver and container runtime"},
	{"attest", "secure boot measurements match the approved image"},
	{"burn-in", "GPU stress run finishes with no memory or link errors"},
	{"join", "node joins the cluster with its site label and a tenant taint"},
}

// Provision runs the next gate on a node. A failed gate quarantines it.
func (w *World) Provision(id string) error {
	n := w.node(id)
	switch {
	case n == nil:
		return ErrNotFound
	case n.Quarantined:
		return fmt.Errorf("%w: %s is quarantined, repair it first", ErrInvalid, id)
	case n.Stage >= len(Gates):
		return fmt.Errorf("%w: %s is already serving", ErrInvalid, id)
	case w.site(n.Site).Unreachable:
		return fmt.Errorf("%w: the site link is down", ErrInvalid)
	}
	g := Gates[n.Stage]
	if n.Fault != "" && faultGate(n.Fault) == g.Name {
		n.Quarantined = true
		w.log("provisioner", id+" failed "+g.Name, n.Fault)
		return nil
	}
	n.Stage++
	w.log("provisioner", id+" passed "+g.Name, g.Check)
	if n.Stage == len(Gates) {
		for _, j := range w.Jobs {
			if j.State == "queued" {
				w.place(j)
			}
		}
	}
	return nil
}

func faultGate(fault string) string {
	for _, g := range Gates {
		if len(fault) > len(g.Name) && fault[:len(g.Name)] == g.Name {
			return g.Name
		}
	}
	return "attest"
}

// BringUp pushes every waiting node at a site as far as its gates allow.
func (w *World) BringUp(site string) error {
	if w.site(site) == nil {
		return ErrNotFound
	}
	for _, n := range w.Nodes {
		for n.Site == site && !n.Quarantined && n.Stage < len(Gates) {
			if err := w.Provision(n.ID); err != nil {
				return err
			}
		}
	}
	return nil
}

// Repair records a technician's fix; the node runs the failed gate again.
func (w *World) Repair(id string) error {
	n := w.node(id)
	if n == nil {
		return ErrNotFound
	}
	if !n.Quarantined {
		return fmt.Errorf("%w: %s is not quarantined", ErrInvalid, id)
	}
	n.Quarantined, n.Fault = false, ""
	w.log("technician", id+" repaired", "gate will run again")
	return nil
}
