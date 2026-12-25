// Package audit finds out whether the grader of a Kubernetes task can be trusted. It applies solutions to a model of a
// small cluster, runs the task's own kubectl checks there, and compares the verdict with what the solution really does.
package audit

import (
	"encoding/json"
	"fmt"
	"maps"
	"slices"
	"strings"

	appsv1 "k8s.io/api/apps/v1"
	corev1 "k8s.io/api/core/v1"
	netv1 "k8s.io/api/networking/v1"
	"k8s.io/apimachinery/pkg/api/equality"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
	"k8s.io/apimachinery/pkg/labels"
	"k8s.io/apimachinery/pkg/runtime"
	"k8s.io/apimachinery/pkg/runtime/serializer"
	"k8s.io/apimachinery/pkg/util/intstr"
	"k8s.io/apimachinery/pkg/util/validation"
	"sigs.k8s.io/yaml"
)

var scheme = func() *runtime.Scheme {
	s := runtime.NewScheme()
	for _, add := range []func(*runtime.Scheme) error{corev1.AddToScheme, appsv1.AddToScheme, netv1.AddToScheme} {
		if err := add(s); err != nil {
			panic(err)
		}
	}
	return s
}()

var decoder = serializer.NewCodecFactory(scheme, serializer.EnableStrict).UniversalDeserializer()

type kindInfo struct {
	kind, qualified string // kubectl -o name prints the qualified form
	names           []string
	clusterScoped   bool
}

var kinds = []kindInfo{
	{"Namespace", "namespace", []string{"namespace", "namespaces", "ns"}, true},
	{"Pod", "pod", []string{"pod", "pods", "po"}, false},
	{"Service", "service", []string{"service", "services", "svc"}, false},
	{"Endpoints", "endpoints", []string{"endpoints", "ep"}, false},
	{"ConfigMap", "configmap", []string{"configmap", "configmaps", "cm"}, false},
	{"Secret", "secret", []string{"secret", "secrets"}, false},
	{"Deployment", "deployment.apps", []string{"deployment", "deployments", "deploy", "deployment.apps", "deployments.apps"}, false},
	{"NetworkPolicy", "networkpolicy.networking.k8s.io", []string{"networkpolicy", "networkpolicies", "netpol",
		"networkpolicy.networking.k8s.io", "networkpolicies.networking.k8s.io"}, false},
}

func kindOf(name string) (kindInfo, bool) {
	name = strings.ToLower(name)
	for _, k := range kinds {
		if slices.Contains(k.names, name) {
			return k, true
		}
	}
	return kindInfo{}, false
}

type object interface {
	runtime.Object
	metav1.Object
}

// key names an object the way the pages and the goals do: namespace/kind/name.
func key(ns, kind, name string) string { return ns + "/" + strings.ToLower(kind) + "/" + name }

func keyOf(o object) string {
	return key(o.GetNamespace(), o.GetObjectKind().GroupVersionKind().Kind, o.GetName())
}

func label(o object) string {
	k := o.GetObjectKind().GroupVersionKind().Kind
	if o.GetNamespace() == "" {
		return k + " " + o.GetName()
	}
	return k + " " + o.GetNamespace() + "/" + o.GetName()
}

func splitYAML(text string) []string {
	var docs []string
	var cur []string
	flush := func() {
		body := strings.Join(cur, "\n")
		cur = nil
		for _, l := range strings.Split(body, "\n") {
			if t := strings.TrimSpace(l); t != "" && !strings.HasPrefix(t, "#") {
				docs = append(docs, body)
				return
			}
		}
	}
	for _, l := range strings.Split(strings.ReplaceAll(text, "\r\n", "\n"), "\n") {
		if strings.TrimRight(l, " \t") == "---" {
			flush()
			continue
		}
		cur = append(cur, l)
	}
	flush()
	return docs
}

// decode reads one document with the types of the Kubernetes API itself, so a misspelt field is an error here too.
func decode(doc string) (object, error) {
	j, err := yaml.YAMLToJSONStrict([]byte(doc))
	if err != nil {
		return nil, fmt.Errorf("not valid YAML: %s", strings.TrimPrefix(err.Error(), "yaml: "))
	}
	if !strings.HasPrefix(strings.TrimSpace(string(j)), "{") {
		return nil, fmt.Errorf("this is not a Kubernetes object. Start with apiVersion, kind and metadata")
	}
	raw, gvk, err := decoder.Decode(j, nil, nil)
	if err != nil {
		if runtime.IsNotRegisteredError(err) {
			return nil, fmt.Errorf("this page does not know %q", strings.TrimSpace(gvk.Kind+" "+gvk.GroupVersion().String()))
		}
		if runtime.IsMissingKind(err) || runtime.IsMissingVersion(err) {
			return nil, fmt.Errorf("a document has no kind or no apiVersion")
		}
		return nil, fmt.Errorf("%s", strings.TrimPrefix(err.Error(), "strict decoding error: "))
	}
	o, ok := raw.(object)
	info, known := kindOf(gvk.Kind)
	if !ok || !known || gvk.Kind == "Endpoints" {
		return nil, fmt.Errorf("this page does not model %s", gvk.Kind)
	}
	o.GetObjectKind().SetGroupVersionKind(*gvk)
	if !info.clusterScoped && o.GetNamespace() == "" {
		o.SetNamespace("default")
	}
	setDefaults(o)
	if err := validate(o); err != nil {
		return nil, fmt.Errorf("%s: %w", label(o), err)
	}
	return o, nil
}

func ptr[T any](v T) *T { return &v }

// setDefaults fills in what the API server would, as far as checks commonly read it.
func setDefaults(o object) {
	switch v := o.(type) {
	case *corev1.Namespace:
		if v.Labels == nil {
			v.Labels = map[string]string{}
		}
		v.Labels["kubernetes.io/metadata.name"] = v.Name
	case *corev1.Pod:
		defaultPod(&v.Spec)
		defaultRequests(&v.Spec)
	case *corev1.Service:
		if v.Spec.Type == "" {
			v.Spec.Type = corev1.ServiceTypeClusterIP
		}
		if v.Spec.SessionAffinity == "" {
			v.Spec.SessionAffinity = corev1.ServiceAffinityNone
		}
		for i := range v.Spec.Ports {
			p := &v.Spec.Ports[i]
			if p.Protocol == "" {
				p.Protocol = corev1.ProtocolTCP
			}
			if p.TargetPort == (intstr.IntOrString{}) {
				p.TargetPort = intstr.FromInt32(p.Port)
			}
		}
	case *appsv1.Deployment:
		s := &v.Spec
		if s.Replicas == nil {
			s.Replicas = ptr(int32(1))
		}
		if s.RevisionHistoryLimit == nil {
			s.RevisionHistoryLimit = ptr(int32(10))
		}
		if s.ProgressDeadlineSeconds == nil {
			s.ProgressDeadlineSeconds = ptr(int32(600))
		}
		if s.Strategy.Type == "" {
			s.Strategy.Type = appsv1.RollingUpdateDeploymentStrategyType
		}
		if s.Strategy.Type == appsv1.RollingUpdateDeploymentStrategyType {
			if s.Strategy.RollingUpdate == nil {
				s.Strategy.RollingUpdate = &appsv1.RollingUpdateDeployment{}
			}
			if s.Strategy.RollingUpdate.MaxSurge == nil {
				s.Strategy.RollingUpdate.MaxSurge = ptr(intstr.FromString("25%"))
			}
			if s.Strategy.RollingUpdate.MaxUnavailable == nil {
				s.Strategy.RollingUpdate.MaxUnavailable = ptr(intstr.FromString("25%"))
			}
		}
		defaultPod(&s.Template.Spec)
	case *netv1.NetworkPolicy:
		if len(v.Spec.PolicyTypes) == 0 {
			v.Spec.PolicyTypes = []netv1.PolicyType{netv1.PolicyTypeIngress}
			if len(v.Spec.Egress) > 0 {
				v.Spec.PolicyTypes = append(v.Spec.PolicyTypes, netv1.PolicyTypeEgress)
			}
		}
		for i := range v.Spec.Ingress {
			defaultPolicyPorts(v.Spec.Ingress[i].Ports)
		}
		for i := range v.Spec.Egress {
			defaultPolicyPorts(v.Spec.Egress[i].Ports)
		}
	}
}

func defaultPolicyPorts(ports []netv1.NetworkPolicyPort) {
	for i := range ports {
		if ports[i].Protocol == nil {
			ports[i].Protocol = ptr(corev1.ProtocolTCP)
		}
	}
}

func defaultPod(s *corev1.PodSpec) {
	if s.RestartPolicy == "" {
		s.RestartPolicy = corev1.RestartPolicyAlways
	}
	if s.DNSPolicy == "" {
		s.DNSPolicy = corev1.DNSClusterFirst
	}
	for i := range s.Containers {
		c := &s.Containers[i]
		if c.ImagePullPolicy == "" {
			c.ImagePullPolicy = corev1.PullIfNotPresent
			if floating(c.Image) {
				c.ImagePullPolicy = corev1.PullAlways
			}
		}
		for j := range c.Ports {
			if c.Ports[j].Protocol == "" {
				c.Ports[j].Protocol = corev1.ProtocolTCP
			}
		}
	}
}

// defaultRequests copies limits to missing requests. The API server does that for pods, not for a deployment's template.
func defaultRequests(s *corev1.PodSpec) {
	for i := range s.Containers {
		c := &s.Containers[i]
		for name, limit := range c.Resources.Limits {
			if _, set := c.Resources.Requests[name]; !set {
				if c.Resources.Requests == nil {
					c.Resources.Requests = corev1.ResourceList{}
				}
				c.Resources.Requests[name] = limit.DeepCopy()
			}
		}
	}
}

// floating reports an image whose content can change under the same name.
func floating(image string) bool {
	if strings.Contains(image, "@sha256:") {
		return false
	}
	_, tag, ok := strings.Cut(image[strings.LastIndex(image, "/")+1:], ":")
	return !ok || tag == "latest"
}

func validate(o object) error {
	if errs := validation.IsDNS1123Subdomain(o.GetName()); len(errs) > 0 {
		return fmt.Errorf("metadata.name is missing or not a valid name")
	}
	switch v := o.(type) {
	case *corev1.Pod:
		return validatePod(&v.Spec)
	case *corev1.Service:
		if len(v.Spec.Ports) == 0 && v.Spec.ClusterIP != "None" {
			return fmt.Errorf("spec.ports is required")
		}
		for i, p := range v.Spec.Ports {
			if p.Port < 1 || p.Port > 65535 {
				return fmt.Errorf("spec.ports[%d].port must be between 1 and 65535", i)
			}
			if len(v.Spec.Ports) > 1 && p.Name == "" {
				return fmt.Errorf("spec.ports[%d].name is required when there is more than one port", i)
			}
			if p.TargetPort.Type == intstr.Int && (p.TargetPort.IntVal < 1 || p.TargetPort.IntVal > 65535) {
				return fmt.Errorf("spec.ports[%d].targetPort must be between 1 and 65535", i)
			}
		}
	case *appsv1.Deployment:
		if v.Spec.Selector == nil {
			return fmt.Errorf("spec.selector is required")
		}
		sel, err := metav1.LabelSelectorAsSelector(v.Spec.Selector)
		if err != nil || sel.Empty() {
			return fmt.Errorf("spec.selector is empty or not valid")
		}
		if !sel.Matches(labels.Set(v.Spec.Template.Labels)) {
			return fmt.Errorf("spec.template.metadata.labels do not match spec.selector")
		}
		if *v.Spec.Replicas < 0 || *v.Spec.Replicas > 100 {
			return fmt.Errorf("spec.replicas must be between 0 and 100 on this page")
		}
		return validatePod(&v.Spec.Template.Spec)
	case *netv1.NetworkPolicy:
		selectors := []*metav1.LabelSelector{&v.Spec.PodSelector}
		var peers []netv1.NetworkPolicyPeer
		for _, r := range v.Spec.Ingress {
			peers = append(peers, r.From...)
		}
		for _, r := range v.Spec.Egress {
			peers = append(peers, r.To...)
		}
		for _, p := range peers {
			if p.PodSelector == nil && p.NamespaceSelector == nil && p.IPBlock == nil {
				return fmt.Errorf("a peer names neither pods, namespaces nor an address block")
			}
			selectors = append(selectors, p.PodSelector, p.NamespaceSelector)
		}
		for _, s := range selectors {
			if _, err := metav1.LabelSelectorAsSelector(s); err != nil {
				return fmt.Errorf("a selector is not valid: %w", err)
			}
		}
	}
	return nil
}

func validatePod(s *corev1.PodSpec) error {
	if len(s.Containers) == 0 {
		return fmt.Errorf("spec.containers is required")
	}
	seen := map[string]bool{}
	for _, c := range s.Containers {
		if len(validation.IsDNS1123Label(c.Name)) > 0 || seen[c.Name] {
			return fmt.Errorf("container name %q is missing, not valid or used twice", c.Name)
		}
		seen[c.Name] = true
		if c.Image == "" {
			return fmt.Errorf("container %s has no image", c.Name)
		}
		for name, limit := range c.Resources.Limits {
			if req, ok := c.Resources.Requests[name]; ok && req.Cmp(limit) > 0 {
				return fmt.Errorf("container %s requests more %s than its limit", c.Name, name)
			}
		}
	}
	return nil
}

// notModelled lists fields that could change the outcome in a real cluster but are ignored here.
func notModelled(o object) []string {
	var out []string
	add := func(on bool, field string) {
		if on {
			out = append(out, field+" in "+label(o))
		}
	}
	pod := func(s *corev1.PodSpec) {
		add(len(s.NodeSelector) > 0, "nodeSelector")
		add(s.Affinity != nil, "affinity")
		add(len(s.Tolerations) > 0, "tolerations")
		add(len(s.TopologySpreadConstraints) > 0, "topologySpreadConstraints")
		add(s.PriorityClassName != "", "priorityClassName")
		add(s.HostNetwork, "hostNetwork")
		add(s.SecurityContext != nil, "securityContext")
		add(len(s.InitContainers) > 0, "initContainers")
		add(s.ServiceAccountName != "", "serviceAccountName")
		for _, v := range s.Volumes {
			add(v.ConfigMap == nil && v.Secret == nil && v.EmptyDir == nil, "volume "+v.Name)
		}
		for _, c := range s.Containers {
			add(c.StartupProbe != nil, "startupProbe")
			add(c.SecurityContext != nil, "container securityContext")
			add(c.Lifecycle != nil, "lifecycle")
			for _, p := range []*corev1.Probe{c.ReadinessProbe, c.LivenessProbe} {
				add(p != nil && (p.Exec != nil || p.GRPC != nil), "exec or gRPC probe")
			}
		}
	}
	switch v := o.(type) {
	case *corev1.Pod:
		pod(&v.Spec)
	case *appsv1.Deployment:
		pod(&v.Spec.Template.Spec)
		add(v.Spec.Paused, "paused")
	case *corev1.Service:
		add(v.Spec.Type != corev1.ServiceTypeClusterIP, "type "+string(v.Spec.Type))
		add(v.Spec.ClusterIP == "None", "headless Service")
	case *netv1.NetworkPolicy:
		for _, r := range v.Spec.Ingress {
			for _, p := range r.From {
				add(p.IPBlock != nil, "ipBlock")
			}
		}
		for _, r := range v.Spec.Egress {
			for _, p := range r.To {
				add(p.IPBlock != nil, "ipBlock")
			}
		}
	}
	slices.Sort(out)
	return slices.Compact(out)
}

func toMap(o any) map[string]any {
	b, err := json.Marshal(o)
	if err != nil {
		return nil
	}
	var m map[string]any
	if json.Unmarshal(b, &m) != nil {
		return nil
	}
	return m
}

func clone(m map[string]object) map[string]object { return maps.Clone(m) }

func sameSpec(a, b object) bool {
	switch x := a.(type) {
	case *appsv1.Deployment:
		y, ok := b.(*appsv1.Deployment)
		return ok && equality.Semantic.DeepEqual(x.Spec, y.Spec)
	default:
		return equality.Semantic.DeepEqual(toMap(a)["spec"], toMap(b)["spec"]) && equality.Semantic.DeepEqual(toMap(a)["data"], toMap(b)["data"])
	}
}

// Names lists the objects of a manifest as namespace/kind/name, namespaces left out.
func Names(text string) []string {
	objects, _, _ := decodeAll(text)
	var out []string
	for _, o := range objects {
		if o.GetNamespace() != "" {
			out = append(out, keyOf(o))
		}
	}
	return out
}
