// Package v1alpha1 holds the two kinds the controller works on. TenantCluster is what a customer
// orders; Machine is the provider's own record of one server and is never shown to the customer.
package v1alpha1

import (
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
	"k8s.io/apimachinery/pkg/runtime"
	"k8s.io/apimachinery/pkg/runtime/schema"
	"k8s.io/apimachinery/pkg/types"
)

var GroupVersion = schema.GroupVersion{Group: "metal.example.com", Version: "v1alpha1"}

// Finalizer keeps a deleted TenantCluster in the API until its servers are wiped.
const Finalizer = "metal.example.com/wipe-servers"

type Role string

const (
	ControlPlane Role = "control-plane"
	Worker       Role = "worker"
)

type Phase string

const (
	Waiting      Phase = "WaitingForServers"
	Provisioning Phase = "Provisioning"
	Ready        Phase = "Ready"
	Deleting     Phase = "Deleting"
)

type TenantClusterSpec struct {
	Customer      string `json:"customer"`
	Version       string `json:"version"`
	ControlPlanes int    `json:"controlPlanes"`
	Workers       int    `json:"workers,omitempty"`
}

// TenantClusterStatus says how far the order is, and on purpose not which servers serve it.
type TenantClusterStatus struct {
	Phase              Phase `json:"phase,omitempty"`
	ReadyServers       int   `json:"readyServers,omitempty"`
	ObservedGeneration int64 `json:"observedGeneration,omitempty"`
}

type TenantCluster struct {
	metav1.TypeMeta   `json:",inline"`
	metav1.ObjectMeta `json:"metadata,omitempty"`
	Spec              TenantClusterSpec   `json:"spec"`
	Status            TenantClusterStatus `json:"status,omitempty"`
}

type TenantClusterList struct {
	metav1.TypeMeta `json:",inline"`
	metav1.ListMeta `json:"metadata,omitempty"`
	Items           []TenantCluster `json:"items"`
}

// ClaimRef binds a server to one cluster. The UID tells a cluster from a later one of the same name.
type ClaimRef struct {
	Cluster string    `json:"cluster"`
	UID     types.UID `json:"uid"`
	Role    Role      `json:"role"`
}

type MachineSpec struct {
	Rack     string    `json:"rack"`
	Faulty   bool      `json:"faulty,omitempty"`
	ClaimRef *ClaimRef `json:"claimRef,omitempty"`
}

type Machine struct {
	metav1.TypeMeta   `json:",inline"`
	metav1.ObjectMeta `json:"metadata,omitempty"`
	Spec              MachineSpec `json:"spec"`
}

type MachineList struct {
	metav1.TypeMeta `json:",inline"`
	metav1.ListMeta `json:"metadata,omitempty"`
	Items           []Machine `json:"items"`
}

func AddToScheme(s *runtime.Scheme) error {
	s.AddKnownTypes(GroupVersion, &TenantCluster{}, &TenantClusterList{}, &Machine{}, &MachineList{})
	metav1.AddToGroupVersion(s, GroupVersion)
	return nil
}

func (in *TenantCluster) DeepCopy() *TenantCluster {
	out := *in
	in.ObjectMeta.DeepCopyInto(&out.ObjectMeta)
	return &out
}

func (in *TenantCluster) DeepCopyObject() runtime.Object { return in.DeepCopy() }

func (in *TenantClusterList) DeepCopyObject() runtime.Object {
	out := *in
	in.ListMeta.DeepCopyInto(&out.ListMeta)
	out.Items = make([]TenantCluster, len(in.Items))
	for i := range in.Items {
		out.Items[i] = *in.Items[i].DeepCopy()
	}
	return &out
}

func (in *Machine) DeepCopy() *Machine {
	out := *in
	in.ObjectMeta.DeepCopyInto(&out.ObjectMeta)
	if in.Spec.ClaimRef != nil {
		ref := *in.Spec.ClaimRef
		out.Spec.ClaimRef = &ref
	}
	return &out
}

func (in *Machine) DeepCopyObject() runtime.Object { return in.DeepCopy() }

func (in *MachineList) DeepCopyObject() runtime.Object {
	out := *in
	in.ListMeta.DeepCopyInto(&out.ListMeta)
	out.Items = make([]Machine, len(in.Items))
	for i := range in.Items {
		out.Items[i] = *in.Items[i].DeepCopy()
	}
	return &out
}
