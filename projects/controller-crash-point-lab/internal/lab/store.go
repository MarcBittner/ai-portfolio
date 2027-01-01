package lab

import (
	"context"
	"encoding/json"
	"reflect"

	jsonpatch "gopkg.in/evanphx/json-patch.v4"
	coordinationv1 "k8s.io/api/coordination/v1"
	"k8s.io/apimachinery/pkg/runtime"
	"k8s.io/apimachinery/pkg/runtime/serializer"
	clienttesting "k8s.io/client-go/testing"
	"sigs.k8s.io/controller-runtime/pkg/client"
	"sigs.k8s.io/controller-runtime/pkg/client/fake"

	"controller-crash-point-lab/api/v1alpha1"
)

// Store gives each run an empty Kubernetes API and the namespace to work in.
type Store func(context.Context) (c client.Client, namespace string, err error)

var Scheme = func() *runtime.Scheme {
	s := runtime.NewScheme()
	for _, add := range []func(*runtime.Scheme) error{coordinationv1.AddToScheme, v1alpha1.AddToScheme} {
		if err := add(s); err != nil {
			panic(err)
		}
	}
	return s
}()

// InMemory is controller-runtime's own test client. It keeps resource versions, finalizers and the
// status subresource as an API server does; envtest_test.go holds it against a real one. The plain
// object tracker leaves out managedFields, which the controller does not use and which cost most of
// the time.
func InMemory(context.Context) (client.Client, string, error) {
	c := fake.NewClientBuilder().
		WithScheme(Scheme).
		WithObjectTracker(clienttesting.NewObjectTracker(Scheme, serializer.NewCodecFactory(Scheme).UniversalDecoder())).
		WithStatusSubresource(&v1alpha1.TenantCluster{}).
		Build()
	return quickPatch{c}, "fleet", nil
}

// quickPatch does a merge patch as the server does: on the object as it is now, whatever the sender
// had read. The test client's own Patch gives the same result but walks the call stack each time,
// which made up two thirds of a run.
type quickPatch struct {
	client.Client
}

func merge(ctx context.Context, c client.Client, obj client.Object, patch client.Patch) error {
	data, err := patch.Data(obj)
	if err != nil {
		return err
	}
	if err := c.Get(ctx, client.ObjectKeyFromObject(obj), obj); err != nil {
		return err
	}
	now, err := json.Marshal(obj)
	if err != nil {
		return err
	}
	next, err := jsonpatch.MergePatch(now, data)
	if err != nil {
		return err
	}
	// Decoding into the old value would keep the fields that the patch removed.
	reflect.ValueOf(obj).Elem().SetZero()
	return json.Unmarshal(next, obj)
}

func (q quickPatch) Patch(ctx context.Context, obj client.Object, patch client.Patch, _ ...client.PatchOption) error {
	if err := merge(ctx, q.Client, obj, patch); err != nil {
		return err
	}
	return q.Update(ctx, obj)
}

func (q quickPatch) Status() client.SubResourceWriter {
	return quickStatus{q.Client.Status(), q.Client}
}

type quickStatus struct {
	client.SubResourceWriter
	c client.Client
}

func (q quickStatus) Patch(ctx context.Context, obj client.Object, patch client.Patch, _ ...client.SubResourcePatchOption) error {
	if err := merge(ctx, q.c, obj, patch); err != nil {
		return err
	}
	return q.Update(ctx, obj)
}
