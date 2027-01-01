package pipeline

import (
	"context"
	"encoding/json"

	"cutoffcheck/internal/devices"
	"cutoffcheck/internal/engine"
	"cutoffcheck/internal/netmodel"
)

// Found is something on the devices that is not as the code says, and how it was noticed.
type Found struct {
	How     string          `json:"how"`
	Kind    string          `json:"kind"`
	Device  string          `json:"device"`
	Name    string          `json:"name"`
	Body    json.RawMessage `json:"body,omitempty"`
	Address string          `json:"address,omitempty"`
	Action  string          `json:"action,omitempty"`
}

const (
	ByRead = "read" // Terraform's refresh of a resource it manages
	ByList = "list" // the device's whole list against the state
)

// Unmanaged is what is on the devices but in neither the state nor the code.
func Unmanaged(plan *Plan, all []netmodel.Object) []netmodel.Object {
	known := map[string]bool{}
	for _, list := range [][]netmodel.Object{plan.Before, plan.After} {
		for _, o := range list {
			known[o.Key()] = true
		}
	}
	// A resource that drifted away is still the code's.
	for _, d := range plan.Drift {
		known[netmodel.Object{Kind: d.Kind, Device: d.Device, Name: d.Name}.Key()] = true
	}
	var out []netmodel.Object
	for _, o := range all {
		if !known[o.Key()] {
			out = append(out, o)
		}
	}
	return out
}

func Drift(plan *Plan, all []netmodel.Object) []Found {
	var out []Found
	for _, d := range plan.Drift {
		out = append(out, Found{How: ByRead, Kind: d.Kind, Device: d.Device, Name: d.Name, Address: d.Address, Action: d.Action})
	}
	for _, o := range Unmanaged(plan, all) {
		out = append(out, Found{How: ByList, Kind: o.Kind, Device: o.Device, Name: o.Name, Body: o.Body})
	}
	return out
}

// Result is the answer to "who loses their connection".
type Result struct {
	Report engine.Report
	Found  []Found
}

// Judge compares the devices as they are with the devices as this plan would leave them.
// What nobody manages stays where it is, on both sides.
func Judge(topo netmodel.Topology, plan *Plan, all []netmodel.Object) (Result, error) {
	extra := Unmanaged(plan, all)
	before, err := netmodel.FromObjects(append(append([]netmodel.Object{}, plan.Before...), extra...))
	if err != nil {
		return Result{}, err
	}
	after, err := netmodel.FromObjects(append(append([]netmodel.Object{}, plan.After...), extra...))
	if err != nil {
		return Result{}, err
	}
	report, err := engine.Compare(topo, before, after)
	return Result{report, Drift(plan, all)}, err
}

// JudgeDrift says what the hand changes opened and closed: the network the code describes
// against the devices as they are now.
func JudgeDrift(topo netmodel.Topology, plan *Plan, all []netmodel.Object) (Result, error) {
	intended, err := netmodel.FromObjects(plan.After)
	if err != nil {
		return Result{}, err
	}
	actual, err := netmodel.FromObjects(all)
	if err != nil {
		return Result{}, err
	}
	report, err := engine.Compare(topo, intended, actual)
	return Result{report, Drift(plan, all)}, err
}

// Remove deletes what nobody manages, inside a locked session.
func Remove(found []Found) func(context.Context, devices.Client) error {
	return func(ctx context.Context, c devices.Client) error {
		for _, f := range found {
			if f.How == ByList {
				if err := c.Delete(ctx, f.Kind, f.Device, f.Name); err != nil {
					return err
				}
			}
		}
		return nil
	}
}
