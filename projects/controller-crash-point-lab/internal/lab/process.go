package lab

import (
	"context"
	"fmt"

	apierrors "k8s.io/apimachinery/pkg/api/errors"
	"sigs.k8s.io/controller-runtime/pkg/client"
	"sigs.k8s.io/controller-runtime/pkg/controller/controllerutil"

	"controller-crash-point-lab/api/v1alpha1"
	"controller-crash-point-lab/internal/metal"
)

// process is one running copy of the controller. Everything the reconciler sends passes through
// here, which is where a fault strikes.
type process struct {
	client.Client // the real or in-memory API
	w             *world
	id            int // 1 is the first controller, 2 its replacement
	cluster       *v1alpha1.TenantCluster
	cache         *snapshot // nil: the cache is up to date
}

type crashed struct{}

type snapshot struct {
	clusters v1alpha1.TenantClusterList
	machines v1alpha1.MachineList
}

// send carries out one write. landed tells the monitor what changed.
func (p *process) send(ctx context.Context, w Write, do func() error, landed func()) error {
	n := p.w.begin(p, w)
	strike := p.id == 1 && n == p.w.plan.Write
	apply := func() error {
		err := do()
		if err == nil {
			landed()
			p.w.monitor.look()
		}
		p.w.record(p, n, w, err)
		return err
	}
	if !strike {
		err := apply()
		if p.id == 2 && p.w.frozen != nil && p.w.newWrites() == p.w.plan.Wake {
			p.w.wake()
		}
		return err
	}
	switch p.w.plan.Fault {
	case Crash:
		_ = apply()
		p.w.note(p.id, "The controller dies here, before it learns whether the write landed.")
		panic(crashed{})
	case ReplyLost:
		if err := apply(); err != nil {
			return err
		}
		p.w.note(p.id, "The reply is lost. The controller believes the write may have failed.")
		return apierrors.NewTimeoutError("the reply was lost", 0)
	case Refused:
		p.w.note(p.id, "Not carried out: "+w.Text+". The other side answers that it is unavailable.")
		return apierrors.NewServiceUnavailable("try again later")
	case Freeze:
		p.w.freeze(w)
		return apply()
	case OldCache:
		err := apply()
		p.w.oldRound = true
		return err
	}
	return apply()
}

func (p *process) Get(ctx context.Context, key client.ObjectKey, obj client.Object, opts ...client.GetOption) error {
	p.w.cost.CacheReads++
	if p.cache != nil {
		if tc, ok := obj.(*v1alpha1.TenantCluster); ok {
			for _, c := range p.cache.clusters.Items {
				if c.Name == key.Name {
					*tc = *c.DeepCopy()
					p.cluster = tc.DeepCopy()
					return nil
				}
			}
			return apierrors.NewNotFound(v1alpha1.GroupVersion.WithResource("tenantclusters").GroupResource(), key.Name)
		}
	}
	err := p.Client.Get(ctx, key, obj, opts...)
	if tc, ok := obj.(*v1alpha1.TenantCluster); ok && err == nil {
		p.cluster = tc.DeepCopy()
	}
	return err
}

func (p *process) List(ctx context.Context, list client.ObjectList, opts ...client.ListOption) error {
	p.w.cost.CacheReads++
	if l, ok := list.(*v1alpha1.MachineList); ok && p.cache != nil {
		*l = *p.cache.machines.DeepCopyObject().(*v1alpha1.MachineList)
		return nil
	}
	return p.Client.List(ctx, list, opts...)
}

// liveReader is what the reconciler uses to read past the cache.
type liveReader struct{ p *process }

func (l liveReader) Get(ctx context.Context, key client.ObjectKey, obj client.Object, opts ...client.GetOption) error {
	l.p.w.cost.LiveReads++
	return l.p.Client.Get(ctx, key, obj, opts...)
}

func (l liveReader) List(ctx context.Context, list client.ObjectList, opts ...client.ListOption) error {
	l.p.w.cost.LiveReads++
	return l.p.Client.List(ctx, list, opts...)
}

func (p *process) apiWrite(ctx context.Context, obj client.Object, do func() error) error {
	w := Write{Side: "api", Target: obj.GetName()}
	landed := func() {}
	switch o := obj.(type) {
	case *v1alpha1.Machine:
		if o.Spec.ClaimRef != nil {
			w.Text = fmt.Sprintf("Claim %s for %s", o.Name, p.cluster.Name)
		} else {
			w.Text = fmt.Sprintf("Give up the claim on %s", o.Name)
		}
		landed = func() { p.w.monitor.claimed(o.Name, o.DeepCopy().Spec.ClaimRef) }
	case *v1alpha1.TenantCluster:
		w.Text = "Remove the finalizer from " + o.Name
		if controllerutil.ContainsFinalizer(o, v1alpha1.Finalizer) {
			w.Text = "Add the finalizer to " + o.Name
		}
	}
	return p.send(ctx, w, do, landed)
}

func (p *process) Update(ctx context.Context, obj client.Object, opts ...client.UpdateOption) error {
	return p.apiWrite(ctx, obj, func() error { return p.Client.Update(ctx, obj, opts...) })
}

func (p *process) Patch(ctx context.Context, obj client.Object, patch client.Patch, opts ...client.PatchOption) error {
	return p.apiWrite(ctx, obj, func() error { return p.Client.Patch(ctx, obj, patch, opts...) })
}

type statusWriter struct {
	client.SubResourceWriter
	p *process
}

func (p *process) Status() client.SubResourceWriter { return statusWriter{p.Client.Status(), p} }

func (s statusWriter) send(ctx context.Context, obj client.Object, do func() error) error {
	tc := obj.(*v1alpha1.TenantCluster)
	w := Write{Side: "api", Target: tc.Name, Text: fmt.Sprintf("Report %s: %s, %d of %d ready",
		tc.Name, tc.Status.Phase, tc.Status.ReadyServers, tc.Spec.ControlPlanes+tc.Spec.Workers)}
	return s.p.send(ctx, w, do, func() {})
}

func (s statusWriter) Update(ctx context.Context, obj client.Object, opts ...client.SubResourceUpdateOption) error {
	return s.send(ctx, obj, func() error { return s.SubResourceWriter.Update(ctx, obj, opts...) })
}

func (s statusWriter) Patch(ctx context.Context, obj client.Object, patch client.Patch, opts ...client.SubResourcePatchOption) error {
	return s.send(ctx, obj, func() error { return s.SubResourceWriter.Patch(ctx, obj, patch, opts...) })
}

// hardware is the gateway as one controller process reaches it.
type hardware struct{ p *process }

func (h hardware) Inspect(ctx context.Context, machine string) (metal.Phase, error) {
	h.p.w.cost.Inspects++
	return h.p.w.gateway.Inspect(ctx, machine)
}

func (h hardware) command(ctx context.Context, verb, text string, op metal.Op, do func(context.Context, metal.Op) error) error {
	from := h.p.cluster.UID
	return h.p.send(ctx, Write{Side: "metal", Target: op.Machine, Text: text},
		func() error { return do(ctx, op) },
		func() { h.p.w.monitor.command(verb, op.Machine, from) })
}

func (h hardware) Attach(ctx context.Context, op metal.Op) error {
	return h.command(ctx, "attach", fmt.Sprintf("Put %s on %s's network", op.Machine, op.Customer), op, h.p.w.gateway.Attach)
}

func (h hardware) Install(ctx context.Context, op metal.Op) error {
	return h.command(ctx, "install", fmt.Sprintf("Install %s for %s", op.Machine, op.Customer), op, h.p.w.gateway.Install)
}

func (h hardware) Wipe(ctx context.Context, op metal.Op) error {
	return h.command(ctx, "wipe", "Wipe "+op.Machine, op, h.p.w.gateway.Wipe)
}

func (h hardware) RaiseTerm(ctx context.Context, term int64) error {
	return h.p.w.gateway.RaiseTerm(ctx, term)
}
