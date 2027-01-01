package lab

import (
	"context"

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
	return c, "fleet", nil
}
