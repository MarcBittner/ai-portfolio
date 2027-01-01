// Package controller turns TenantCluster orders into bare-metal servers. It is an ordinary
// controller-runtime reconciler: each pass reads what exists and does what is missing, so there is
// nothing to restore after a restart.
package controller

import (
	"cmp"
	"context"
	"fmt"
	"slices"
	"time"

	coordinationv1 "k8s.io/api/coordination/v1"
	"k8s.io/apimachinery/pkg/types"
	ctrl "sigs.k8s.io/controller-runtime"
	"sigs.k8s.io/controller-runtime/pkg/client"
	"sigs.k8s.io/controller-runtime/pkg/controller/controllerutil"

	"controller-crash-point-lab/api/v1alpha1"
	"controller-crash-point-lab/internal/metal"
)

// Poll is how soon an unfinished cluster is looked at again. Hardware sends no events, so without it
// nobody would notice that an install or a wipe is done.
const Poll = 2 * time.Second

// Guards are the four design choices under test. Each one is a real branch in this file.
type Guards struct {
	// ClaimFirst writes the claim on a Machine before touching the hardware, not after.
	ClaimFirst bool `json:"claimFirst"`
	// VersionCheck sends the resourceVersion with each API write, so a write based on an old read is refused.
	VersionCheck bool `json:"versionCheck"`
	// Fence sends the leader term with each hardware command, so the gateway refuses an old leader.
	Fence bool `json:"fence"`
	// LiveCheck reads the claim, owner and role, from the API server and not from the cache, right before a wipe.
	LiveCheck bool `json:"liveCheck"`
}

func AllGuards() Guards { return Guards{true, true, true, true} }

type Reconciler struct {
	Client client.Client // reads from the informer cache, writes to the API server
	Live   client.Reader // reads from the API server
	Metal  metal.Metal
	Term   int64
	Guards Guards
}

// StartTerm is the first thing a new leader does. The term is the Lease's leaseTransitions, which
// the standard leader election raises whenever the holder changes.
func StartTerm(ctx context.Context, live client.Reader, m metal.Metal, lease types.NamespacedName, me string) (int64, error) {
	var l coordinationv1.Lease
	if err := live.Get(ctx, lease, &l); err != nil {
		return 0, err
	}
	if l.Spec.HolderIdentity == nil || *l.Spec.HolderIdentity != me {
		return 0, fmt.Errorf("%s does not hold the lease", me)
	}
	var term int64 = 1
	if l.Spec.LeaseTransitions != nil {
		term += int64(*l.Spec.LeaseTransitions)
	}
	return term, m.RaiseTerm(ctx, term)
}

func (r *Reconciler) Reconcile(ctx context.Context, req ctrl.Request) (ctrl.Result, error) {
	var tc v1alpha1.TenantCluster
	if err := r.Client.Get(ctx, req.NamespacedName, &tc); err != nil {
		return ctrl.Result{}, client.IgnoreNotFound(err)
	}
	var all v1alpha1.MachineList
	if err := r.Client.List(ctx, &all, client.InNamespace(req.Namespace)); err != nil {
		return ctrl.Result{}, err
	}
	var mine, free []*v1alpha1.Machine
	for i := range all.Items {
		m := &all.Items[i]
		switch {
		case m.Spec.ClaimRef == nil && !m.Spec.Faulty:
			free = append(free, m)
		case m.Spec.ClaimRef != nil && m.Spec.ClaimRef.UID == tc.UID:
			mine = append(mine, m)
		}
	}

	if !tc.DeletionTimestamp.IsZero() {
		left, err := r.release(ctx, &tc, mine)
		if err != nil || left > 0 {
			return ctrl.Result{RequeueAfter: Poll}, err
		}
		if !controllerutil.ContainsFinalizer(&tc, v1alpha1.Finalizer) {
			return ctrl.Result{}, nil
		}
		return ctrl.Result{}, r.write(ctx, &tc, func() { controllerutil.RemoveFinalizer(&tc, v1alpha1.Finalizer) })
	}
	if !controllerutil.ContainsFinalizer(&tc, v1alpha1.Finalizer) {
		if err := r.write(ctx, &tc, func() { controllerutil.AddFinalizer(&tc, v1alpha1.Finalizer) }); err != nil {
			return ctrl.Result{}, err
		}
	}

	ready, surplus, missing, err := r.take(ctx, &tc, mine, free)
	if err != nil {
		return ctrl.Result{}, err
	}
	left, err := r.release(ctx, &tc, surplus)
	if err != nil {
		return ctrl.Result{}, err
	}
	if err := r.report(ctx, &tc, ready, missing); err != nil {
		return ctrl.Result{}, err
	}
	if left > 0 || ready < tc.Spec.ControlPlanes+tc.Spec.Workers || holdsFaulty(mine) {
		return ctrl.Result{RequeueAfter: Poll}, nil
	}
	return ctrl.Result{}, nil
}

func holdsFaulty(mine []*v1alpha1.Machine) bool {
	return slices.ContainsFunc(mine, func(m *v1alpha1.Machine) bool { return m.Spec.Faulty })
}

// take brings the cluster up to its order, role by role, and returns the servers it can give back.
func (r *Reconciler) take(ctx context.Context, tc *v1alpha1.TenantCluster, mine, free []*v1alpha1.Machine) (ready int, surplus []*v1alpha1.Machine, missing int, err error) {
	type slot struct {
		m     *v1alpha1.Machine
		phase metal.Phase
	}
	// Healthy servers are kept before faulty ones, and running ones before unfinished ones.
	rank := func(s slot) int {
		switch {
		case s.m.Spec.Faulty:
			return 2
		case s.phase == metal.Running:
			return 0
		}
		return 1
	}
	racks, held := map[string]int{}, map[v1alpha1.Role][]slot{}
	for _, m := range mine {
		phase, err := r.Metal.Inspect(ctx, m.Name)
		if err != nil {
			return 0, nil, 0, err
		}
		racks[m.Spec.Rack]++
		role := m.Spec.ClaimRef.Role
		held[role] = append(held[role], slot{m, phase})
	}

	want := []struct {
		role v1alpha1.Role
		n    int
	}{{v1alpha1.ControlPlane, tc.Spec.ControlPlanes}, {v1alpha1.Worker, tc.Spec.Workers}}
	lacking, unserved := map[v1alpha1.Role]int{}, map[v1alpha1.Role]int{}
	short := 0
	for _, w := range want {
		slots := held[w.role]
		slices.SortStableFunc(slots, func(a, b slot) int { return cmp.Compare(rank(a), rank(b)) })
		healthy, keptUp, up, serving := 0, 0, 0, 0
		for i, s := range slots {
			if s.phase == metal.Running {
				up++
				if i < w.n {
					keptUp++
				}
			}
			if !s.m.Spec.Faulty || s.phase == metal.Running {
				serving++
			}
			if !s.m.Spec.Faulty {
				healthy++
			}
		}
		for i, s := range slots {
			switch {
			case i < w.n && s.phase == metal.Clean && !s.m.Spec.Faulty:
				if err := r.prepare(ctx, tc, s.m); err != nil {
					return 0, nil, 0, err
				}
			case i >= w.n && (keptUp == w.n || s.phase != metal.Running):
				// A faulty server still serves, so it goes only once its replacement is up.
				surplus = append(surplus, s.m)
			}
		}
		ready += min(up, w.n)
		lacking[w.role] = max(0, w.n-healthy)
		missing += lacking[w.role]
		unserved[w.role] = max(0, w.n-serving)
		short += unserved[w.role]
	}

	// All or nothing: two half-served clusters would wait for each other's servers for ever. Only a
	// replacement may wait alone, because the faulty server still runs: the order comes first.
	if missing > len(free) {
		if short == 0 || short > len(free) {
			return ready, surplus, missing, nil
		}
		lacking = unserved
		missing -= short
	} else {
		missing = 0
	}
	for _, w := range want {
		for range lacking[w.role] {
			best := slices.MinFunc(free, func(a, b *v1alpha1.Machine) int {
				return cmp.Or(cmp.Compare(racks[a.Spec.Rack], racks[b.Spec.Rack]), cmp.Compare(a.Name, b.Name))
			})
			free = slices.DeleteFunc(free, func(m *v1alpha1.Machine) bool { return m == best })
			racks[best.Spec.Rack]++
			if err := r.claim(ctx, tc, best, w.role); err != nil {
				return 0, nil, 0, err
			}
		}
	}
	return ready, surplus, missing, nil
}

func (r *Reconciler) claim(ctx context.Context, tc *v1alpha1.TenantCluster, m *v1alpha1.Machine, role v1alpha1.Role) error {
	record := func() error {
		return r.write(ctx, m, func() {
			m.Spec.ClaimRef = &v1alpha1.ClaimRef{Cluster: tc.Name, UID: tc.UID, Role: role}
		})
	}
	if r.Guards.ClaimFirst {
		if err := record(); err != nil {
			return err
		}
		return r.prepare(ctx, tc, m)
	}
	if err := r.prepare(ctx, tc, m); err != nil {
		return err
	}
	return record()
}

func (r *Reconciler) prepare(ctx context.Context, tc *v1alpha1.TenantCluster, m *v1alpha1.Machine) error {
	if err := r.Metal.Attach(ctx, r.op(tc, m)); err != nil {
		return err
	}
	return r.Metal.Install(ctx, r.op(tc, m))
}

// release wipes servers and gives up the claim only once the wipe is done. It returns how many are left.
func (r *Reconciler) release(ctx context.Context, tc *v1alpha1.TenantCluster, machines []*v1alpha1.Machine) (int, error) {
	left := len(machines)
	for _, m := range machines {
		if r.Guards.LiveCheck {
			var now v1alpha1.Machine
			if err := r.Live.Get(ctx, client.ObjectKeyFromObject(m), &now); err != nil {
				return left, err
			}
			if now.Spec.ClaimRef == nil || now.Spec.ClaimRef.UID != tc.UID {
				left--
				continue
			}
			if now.Spec.ClaimRef.Role != m.Spec.ClaimRef.Role {
				continue // given back and taken again since the cache was read: the next pass decides
			}
			m = &now
		}
		phase, err := r.Metal.Inspect(ctx, m.Name)
		if err != nil {
			return left, err
		}
		switch phase {
		case metal.Running, metal.Installing:
			if err := r.Metal.Wipe(ctx, r.op(tc, m)); err != nil {
				return left, err
			}
		case metal.Clean:
			if err := r.write(ctx, m, func() { m.Spec.ClaimRef = nil }); err != nil {
				return left, err
			}
			left--
		}
	}
	return left, nil
}

func (r *Reconciler) report(ctx context.Context, tc *v1alpha1.TenantCluster, ready, missing int) error {
	next := v1alpha1.TenantClusterStatus{Phase: v1alpha1.Provisioning, ReadyServers: ready, ObservedGeneration: tc.Generation}
	switch {
	case ready == tc.Spec.ControlPlanes+tc.Spec.Workers:
		next.Phase = v1alpha1.Ready
	case missing > 0:
		next.Phase = v1alpha1.Waiting
	}
	if next == tc.Status {
		return nil
	}
	before := tc.DeepCopy()
	tc.Status = next
	if r.Guards.VersionCheck {
		return r.Client.Status().Update(ctx, tc)
	}
	return r.Client.Status().Patch(ctx, tc, client.MergeFrom(before))
}

// write changes an object. Without the version check it is a plain merge patch: the last writer wins.
func (r *Reconciler) write(ctx context.Context, obj client.Object, change func()) error {
	before := obj.DeepCopyObject().(client.Object)
	change()
	if r.Guards.VersionCheck {
		return r.Client.Update(ctx, obj)
	}
	return r.Client.Patch(ctx, obj, client.MergeFrom(before))
}

func (r *Reconciler) op(tc *v1alpha1.TenantCluster, m *v1alpha1.Machine) metal.Op {
	op := metal.Op{Machine: m.Name, Customer: tc.Spec.Customer}
	if r.Guards.Fence {
		op.Term = r.Term
	}
	return op
}
