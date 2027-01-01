package controller

import (
	"context"
	"os"
	"testing"
	"time"

	coordinationv1 "k8s.io/api/coordination/v1"
	corev1 "k8s.io/api/core/v1"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
	"k8s.io/apimachinery/pkg/runtime"
	"k8s.io/apimachinery/pkg/types"
	"k8s.io/client-go/rest"
	"k8s.io/client-go/tools/leaderelection/resourcelock"
	ctrl "sigs.k8s.io/controller-runtime"
	"sigs.k8s.io/controller-runtime/pkg/client"
	"sigs.k8s.io/controller-runtime/pkg/envtest"
	"sigs.k8s.io/controller-runtime/pkg/metrics/server"

	"controller-crash-point-lab/api/v1alpha1"
	"controller-crash-point-lab/internal/metal"
)

var leaseKey = types.NamespacedName{Namespace: "default", Name: "bare-metal-controller"}

func runManager(t *testing.T, cfg *rest.Config, s *runtime.Scheme, gw *metal.Gateway, me string) (stop func()) {
	t.Helper()
	lock, err := resourcelock.NewFromKubeconfig(resourcelock.LeasesResourceLock, leaseKey.Namespace, leaseKey.Name,
		resourcelock.ResourceLockConfig{Identity: me}, cfg, time.Second)
	if err != nil {
		t.Fatal(err)
	}
	long, renew, retry := 3*time.Second, 2*time.Second, 200*time.Millisecond
	mgr, err := ctrl.NewManager(cfg, ctrl.Options{
		Scheme: s, Metrics: server.Options{BindAddress: "0"},
		LeaderElection: true, LeaderElectionResourceLockInterface: lock,
		LeaseDuration: &long, RenewDeadline: &renew, RetryPeriod: &retry,
	})
	if err != nil {
		t.Fatal(err)
	}
	if err := Setup(mgr, gw, leaseKey, me, AllGuards()); err != nil {
		t.Fatal(err)
	}
	ctx, cancel := context.WithCancel(context.Background())
	done := make(chan struct{})
	go func() { defer close(done); _ = mgr.Start(ctx) }()
	return func() { cancel(); <-done }
}

// The reconciler under a real manager, with real watches and the standard leader election: one
// controller builds a cluster, another takes over and hands the server to the next customer.
func TestUnderAManagerWithLeaderElection(t *testing.T) {
	if os.Getenv("KUBEBUILDER_ASSETS") == "" {
		t.Skip("KUBEBUILDER_ASSETS is not set, so there is no API server to run against")
	}
	env := &envtest.Environment{CRDDirectoryPaths: []string{"../../api/v1alpha1/crds.yaml"}, ErrorIfCRDPathMissing: true}
	cfg, err := env.Start()
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = env.Stop() })
	s := runtime.NewScheme()
	for _, add := range []func(*runtime.Scheme) error{coordinationv1.AddToScheme, corev1.AddToScheme, v1alpha1.AddToScheme} {
		if err := add(s); err != nil {
			t.Fatal(err)
		}
	}
	c, err := client.New(cfg, client.Options{Scheme: s})
	if err != nil {
		t.Fatal(err)
	}
	ctx := context.Background()
	gw := metal.NewGateway("m01")
	ticking := time.NewTicker(200 * time.Millisecond)
	defer ticking.Stop()
	go func() {
		for range ticking.C {
			gw.Tick()
		}
	}()
	create := func(o client.Object) {
		t.Helper()
		if err := c.Create(ctx, o); err != nil {
			t.Fatal(err)
		}
	}
	order := func(name, customer string) *v1alpha1.TenantCluster {
		return &v1alpha1.TenantCluster{
			ObjectMeta: metav1.ObjectMeta{Name: name, Namespace: "default"},
			Spec:       v1alpha1.TenantClusterSpec{Customer: customer, Version: "v1.36", ControlPlanes: 1},
		}
	}
	untilReady := func(name string) {
		t.Helper()
		var tc v1alpha1.TenantCluster
		for end := time.Now().Add(40 * time.Second); time.Now().Before(end); time.Sleep(50 * time.Millisecond) {
			if err := c.Get(ctx, client.ObjectKey{Namespace: "default", Name: name}, &tc); err != nil {
				t.Fatal(err)
			}
			if tc.Status.Phase == v1alpha1.Ready {
				return
			}
		}
		t.Fatalf("%s is still %+v", name, tc.Status)
	}
	term := func() int32 {
		t.Helper()
		var l coordinationv1.Lease
		if err := c.Get(ctx, leaseKey, &l); err != nil {
			t.Fatal(err)
		}
		return *l.Spec.LeaseTransitions
	}

	create(&v1alpha1.Machine{ObjectMeta: metav1.ObjectMeta{Name: "m01", Namespace: "default"}, Spec: v1alpha1.MachineSpec{Rack: "r1"}})
	old := order("old", "larkspur")
	create(old)
	stop := runManager(t, cfg, s, gw, "first")
	untilReady("old")
	before := term()
	stop()

	create(order("young", "quillfin"))
	if err := c.Delete(ctx, old); err != nil {
		t.Fatal(err)
	}
	defer runManager(t, cfg, s, gw, "second")()
	untilReady("young")
	if after := term(); after <= before {
		t.Fatalf("the lease's transitions went from %d to %d; the fence needs them to grow", before, after)
	}
	if got := gw.Servers()["m01"]; got.Network != "quillfin" || len(got.Disk) != 1 || got.Disk[0] != "quillfin" {
		t.Fatalf("m01 after the handover: %+v", got)
	}
	if err := gw.Wipe(ctx, metal.Op{Machine: "m01", Customer: "larkspur", Term: int64(before) + 1}); err != metal.ErrOldTerm {
		t.Fatalf("a wipe from the first leader: %v", err)
	}
}
