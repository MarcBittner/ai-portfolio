package controller

import (
	"context"
	"sync"

	"k8s.io/apimachinery/pkg/types"
	ctrl "sigs.k8s.io/controller-runtime"
	"sigs.k8s.io/controller-runtime/pkg/client"
	"sigs.k8s.io/controller-runtime/pkg/handler"
	"sigs.k8s.io/controller-runtime/pkg/reconcile"

	"controller-crash-point-lab/api/v1alpha1"
	"controller-crash-point-lab/internal/metal"
)

// Setup runs the reconciler under a manager. lease and me name the leader election lease and this
// process's identity in it. The term is fetched before the first pass, so no command goes out without it.
func Setup(mgr ctrl.Manager, m metal.Metal, lease types.NamespacedName, me string, g Guards) error {
	r := &Reconciler{Client: mgr.GetClient(), Live: mgr.GetAPIReader(), Metal: m, Guards: g}
	var mu sync.Mutex
	withTerm := reconcile.Func(func(ctx context.Context, req ctrl.Request) (ctrl.Result, error) {
		mu.Lock()
		defer mu.Unlock()
		if r.Term == 0 {
			term, err := StartTerm(ctx, r.Live, m, lease, me)
			if err != nil {
				return ctrl.Result{}, err
			}
			r.Term = term
		}
		return r.Reconcile(ctx, req)
	})
	// A claim that changes can free or take servers for any cluster, so every cluster looks again.
	everyone := handler.EnqueueRequestsFromMapFunc(func(ctx context.Context, o client.Object) []reconcile.Request {
		var l v1alpha1.TenantClusterList
		if err := mgr.GetClient().List(ctx, &l, client.InNamespace(o.GetNamespace())); err != nil {
			return nil
		}
		var out []reconcile.Request
		for _, tc := range l.Items {
			out = append(out, reconcile.Request{NamespacedName: client.ObjectKeyFromObject(&tc)})
		}
		return out
	})
	return ctrl.NewControllerManagedBy(mgr).
		Named("tenantcluster-"+me).
		For(&v1alpha1.TenantCluster{}).
		Watches(&v1alpha1.Machine{}, everyone).
		Complete(withTerm)
}
