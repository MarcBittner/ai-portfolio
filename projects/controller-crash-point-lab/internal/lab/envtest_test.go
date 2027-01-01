package lab

import (
	"context"
	"fmt"
	"os"
	"reflect"
	"sync/atomic"
	"testing"
	"time"

	corev1 "k8s.io/api/core/v1"
	"k8s.io/apimachinery/pkg/runtime"
	"sigs.k8s.io/controller-runtime/pkg/client"
	"sigs.k8s.io/controller-runtime/pkg/envtest"

	"controller-crash-point-lab/internal/controller"
)

// realServer starts a kube-apiserver with etcd and gives each run a namespace of its own. ci.sh
// fetches the two programs; without them the comparison is skipped.
func realServer(t *testing.T) Store {
	t.Helper()
	if os.Getenv("KUBEBUILDER_ASSETS") == "" {
		t.Skip("KUBEBUILDER_ASSETS is not set, so there is no API server to compare with")
	}
	env := &envtest.Environment{CRDDirectoryPaths: []string{"../../api/v1alpha1/crds.yaml"}, ErrorIfCRDPathMissing: true}
	// A consistent list waits for the watch cache to catch up, about 100 ms each time. Without that
	// cache it reads etcd directly: the same answer, sooner.
	env.ControlPlane.GetAPIServer().Configure().Set("watch-cache", "false")
	cfg, err := env.Start()
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() {
		if err := env.Stop(); err != nil {
			t.Log(err)
		}
	})
	cfg.QPS = -1
	s := runtime.NewScheme()
	if err := corev1.AddToScheme(s); err != nil {
		t.Fatal(err)
	}
	admin, err := client.New(cfg, client.Options{Scheme: s})
	if err != nil {
		t.Fatal(err)
	}
	c, err := client.New(cfg, client.Options{Scheme: Scheme})
	if err != nil {
		t.Fatal(err)
	}
	var n atomic.Int64
	return func(ctx context.Context) (client.Client, string, error) {
		ns := &corev1.Namespace{}
		ns.Name = fmt.Sprintf("run-%d", n.Add(1))
		return c, ns.Name, admin.Create(ctx, ns)
	}
}

// The page and the tests use controller-runtime's in-memory client. Here every run is repeated
// against a real API server, and every cell has to come out the same.
func TestInMemoryAgreesWithARealAPIServer(t *testing.T) {
	store := realServer(t)
	guards := map[string]controller.Guards{"all guards": controller.AllGuards()}
	for name, off := range guardSwitches {
		g := controller.AllGuards()
		off(&g)
		guards["without "+name] = g
	}
	runs, start := 0, time.Now()
	for name, g := range guards {
		t.Run(name, func(t *testing.T) {
			want := explore(t, twoWaiting(), g)
			got, err := Explore(context.Background(), store, twoWaiting(), g, nil)
			if err != nil {
				t.Fatal(err)
			}
			if !reflect.DeepEqual(got.Writes, want.Writes) {
				t.Fatalf("the undisturbed runs differ:\n%v\n%v", got.Writes, want.Writes)
			}
			for i := range want.Cells {
				if !reflect.DeepEqual(got.Cells[i], want.Cells[i]) {
					t.Errorf("real %+v %v\nin memory %+v %v", got.Cells[i], got.Cells[i].Harm, want.Cells[i], want.Cells[i].Harm)
				}
			}
			runs += got.Runs
		})
	}
	t.Logf("%d runs on a real API server in %s", runs, time.Since(start).Round(time.Second))
}
