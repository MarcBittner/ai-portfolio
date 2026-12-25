package audit

import (
	"fmt"
	"hash/fnv"
	"maps"
	"slices"
	"strings"

	appsv1 "k8s.io/api/apps/v1"
	corev1 "k8s.io/api/core/v1"
	netv1 "k8s.io/api/networking/v1"
	"k8s.io/apimachinery/pkg/api/equality"
	"k8s.io/apimachinery/pkg/api/resource"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
	"k8s.io/apimachinery/pkg/labels"
	"k8s.io/apimachinery/pkg/util/intstr"
)

const (
	startSeconds = 5   // a new pod needs this long before its first probe
	settled      = 120 // everything that can become ready is ready by then
	dnsPort      = 53
	never        = 1 << 30
)

// Facts are things about the programs in the images that no manifest says.
type Facts struct {
	// Memory a container needs to stay alive, by namespace/deployment/name/container.
	Memory map[string]resource.Quantity `json:"memory,omitempty"`
	// Listens gives the ports a container really serves. Without it the containerPorts of the start state count.
	Listens map[string][]int32 `json:"listens,omitempty"`
}

type pod struct {
	ns, name, owner, ip string
	labels              map[string]string
	spec                corev1.PodSpec
	readyAt             int // seconds after the solution was applied
	trouble             string
	old                 bool
}

func (p pod) ready(t int) bool { return t >= p.readyAt }

// cluster is a start state with a solution applied to it at second 0.
type cluster struct {
	objects map[string]object
	before  map[string]object
	facts   Facts
	refused []string
}

func newCluster(start, solution []object, facts Facts) *cluster {
	c := &cluster{objects: map[string]object{}, facts: facts}
	for _, ns := range []string{"default", "kube-system"} {
		c.objects["/namespace/"+ns] = must("apiVersion: v1\nkind: Namespace\nmetadata: {name: " + ns + "}")
	}
	for _, o := range start {
		c.apply(o)
	}
	c.before = clone(c.objects)
	for _, o := range solution {
		c.apply(o)
	}
	return c
}

func must(doc string) object {
	o, err := decode(doc)
	if err != nil {
		panic(err)
	}
	return o
}

func (c *cluster) apply(o object) {
	o = o.DeepCopyObject().(object)
	k := keyOf(o)
	if ns := o.GetNamespace(); ns != "" && c.objects["/namespace/"+ns] == nil {
		c.refused = append(c.refused, fmt.Sprintf("%s: namespace %s does not exist", label(o), ns))
		return
	}
	was := c.objects[k]
	if was == nil {
		o.SetGeneration(1)
	} else {
		if d, ok := was.(*appsv1.Deployment); ok && !equality.Semantic.DeepEqual(d.Spec.Selector, o.(*appsv1.Deployment).Spec.Selector) {
			c.refused = append(c.refused, label(o)+": spec.selector cannot be changed after creation")
			return
		}
		o.SetGeneration(was.GetGeneration())
		if !sameSpec(was, o) {
			o.SetGeneration(was.GetGeneration() + 1)
		}
	}
	switch o.(type) {
	case *appsv1.Deployment, *netv1.NetworkPolicy:
	default:
		o.SetGeneration(0) // the API server counts versions only for some kinds
	}
	c.objects[k] = o
}

func (c *cluster) sorted() []object {
	out := make([]object, 0, len(c.objects))
	for _, k := range slices.Sorted(maps.Keys(c.objects)) {
		out = append(out, c.objects[k])
	}
	return out
}

func hash(parts ...string) uint32 {
	h := fnv.New32a()
	_, _ = h.Write([]byte(strings.Join(parts, "|")))
	return h.Sum32()
}

func podIP(name string) string {
	h := hash(name)
	return fmt.Sprintf("10.42.%d.%d", h>>8%250, h%250+2)
}

// podsOf returns the pods of a deployment at second t. A rolling update keeps the old ones until the new ones are ready.
func (c *cluster) podsOf(d *appsv1.Deployment, t int) []pod {
	build := func(d *appsv1.Deployment, bornAt int, old bool) []pod {
		var out []pod
		for i := range int(*d.Spec.Replicas) {
			name := fmt.Sprintf("%s-%08x-%d", d.Name, hash(fmt.Sprint(toMap(d.Spec.Template))), i)
			p := pod{ns: d.Namespace, name: name, owner: d.Name, ip: podIP(d.Namespace + name), labels: d.Spec.Template.Labels,
				spec: d.Spec.Template.Spec, old: old}
			p.readyAt, p.trouble = c.start(p, bornAt)
			out = append(out, p)
		}
		return out
	}
	long := -10 * settled
	was, _ := c.before[keyOf(d)].(*appsv1.Deployment)
	if was == nil {
		return build(d, 0, false)
	}
	if equality.Semantic.DeepEqual(was.Spec.Template, d.Spec.Template) {
		pods := build(d, 0, false)
		for i := range pods {
			if i < int(*was.Spec.Replicas) {
				pods[i].readyAt, pods[i].trouble = c.start(pods[i], long)
			}
		}
		return pods
	}
	now := build(d, 0, false)
	if d.Spec.Strategy.Type == appsv1.RecreateDeploymentStrategyType {
		return now
	}
	done := !slices.ContainsFunc(now, func(p pod) bool { return !p.ready(t) })
	if done {
		return now
	}
	want := int(*d.Spec.Replicas)
	surge, down := 0, 0
	if u := d.Spec.Strategy.RollingUpdate; u != nil {
		surge, _ = intstr.GetScaledValueFromIntOrPercent(u.MaxSurge, want, true)
		down, _ = intstr.GetScaledValueFromIntOrPercent(u.MaxUnavailable, want, false)
	}
	if surge == 0 && down == 0 {
		down = 1
	}
	kept := build(was, long, true)
	return append(now[:min(len(now), surge+down)], kept[:min(len(kept), max(0, want-down))]...)
}

// start says when a pod created at bornAt becomes ready, or why it never does.
func (c *cluster) start(p pod, bornAt int) (int, string) {
	at := bornAt + startSeconds
	has := func(kind, name string, optional *bool) bool {
		return c.objects[key(p.ns, kind, name)] != nil || optional != nil && *optional
	}
	for _, v := range p.spec.Volumes {
		if v.ConfigMap != nil && !has("ConfigMap", v.ConfigMap.Name, v.ConfigMap.Optional) {
			return never, "ConfigMap " + v.ConfigMap.Name + " is missing"
		}
		if v.Secret != nil && !has("Secret", v.Secret.SecretName, v.Secret.Optional) {
			return never, "Secret " + v.Secret.SecretName + " is missing"
		}
	}
	for _, k := range p.spec.Containers {
		for _, e := range k.EnvFrom {
			if e.ConfigMapRef != nil && !has("ConfigMap", e.ConfigMapRef.Name, e.ConfigMapRef.Optional) {
				return never, "ConfigMap " + e.ConfigMapRef.Name + " is missing"
			}
			if e.SecretRef != nil && !has("Secret", e.SecretRef.Name, e.SecretRef.Optional) {
				return never, "Secret " + e.SecretRef.Name + " is missing"
			}
		}
		for _, e := range k.Env {
			if e.ValueFrom == nil {
				continue
			}
			if r := e.ValueFrom.ConfigMapKeyRef; r != nil && !has("ConfigMap", r.Name, r.Optional) {
				return never, "ConfigMap " + r.Name + " is missing"
			}
			if r := e.ValueFrom.SecretKeyRef; r != nil && !has("Secret", r.Name, r.Optional) {
				return never, "Secret " + r.Name + " is missing"
			}
		}
		id := key(p.ns, "deployment", p.owner) + "/" + k.Name
		if need, ok := c.facts.Memory[id]; ok {
			if limit, set := k.Resources.Limits[corev1.ResourceMemory]; set && limit.Cmp(need) < 0 {
				return never, fmt.Sprintf("%s needs %s of memory and is killed at %s", k.Name, need.String(), limit.String())
			}
		}
		for _, probe := range []*corev1.Probe{k.LivenessProbe, k.ReadinessProbe} {
			if probe == nil {
				continue
			}
			at = max(at, bornAt+startSeconds+int(probe.InitialDelaySeconds))
			var want intstr.IntOrString
			switch {
			case probe.HTTPGet != nil:
				want = probe.HTTPGet.Port
			case probe.TCPSocket != nil:
				want = probe.TCPSocket.Port
			default:
				continue
			}
			if port, ok := portNumber(p, want); !ok || !c.listens(p, port) {
				return never, fmt.Sprintf("the probe of %s asks port %s, where nothing answers", k.Name, want.String())
			}
		}
	}
	return at, ""
}

func portNumber(p pod, want intstr.IntOrString) (int32, bool) {
	if want.Type == intstr.Int {
		return want.IntVal, true
	}
	for _, k := range p.spec.Containers {
		for _, port := range k.Ports {
			if port.Name == want.StrVal {
				return port.ContainerPort, true
			}
		}
	}
	return 0, false
}

func (c *cluster) listens(p pod, port int32) bool {
	was, _ := c.before[key(p.ns, "Deployment", p.owner)].(*appsv1.Deployment)
	for _, k := range p.spec.Containers {
		if ports, ok := c.facts.Listens[key(p.ns, "deployment", p.owner)+"/"+k.Name]; ok {
			if slices.Contains(ports, port) {
				return true
			}
			continue
		}
		// The program in the image does not move when somebody edits containerPort.
		declared := k
		if was != nil {
			for _, w := range was.Spec.Template.Spec.Containers {
				if w.Name == k.Name {
					declared = w
				}
			}
		}
		if slices.ContainsFunc(declared.Ports, func(x corev1.ContainerPort) bool { return x.ContainerPort == port }) {
			return true
		}
	}
	return false
}

func (c *cluster) pods(t int) []pod {
	var out []pod
	for _, o := range c.sorted() {
		switch v := o.(type) {
		case *appsv1.Deployment:
			out = append(out, c.podsOf(v, t)...)
		case *corev1.Pod:
			p := pod{ns: v.Namespace, name: v.Name, ip: podIP(v.Namespace + v.Name), labels: v.Labels, spec: v.Spec}
			born := 0
			if c.before[keyOf(v)] != nil {
				born = -10 * settled
			}
			p.readyAt, p.trouble = c.start(p, born)
			out = append(out, p)
		}
	}
	return out
}

func (c *cluster) selected(s *corev1.Service, t int, ready bool) []pod {
	var out []pod
	if len(s.Spec.Selector) == 0 {
		return nil
	}
	sel := labels.SelectorFromSet(s.Spec.Selector)
	for _, p := range c.pods(t) {
		if p.ns == s.Namespace && sel.Matches(labels.Set(p.labels)) && p.ready(t) == ready {
			out = append(out, p)
		}
	}
	return out
}

func matches(s *metav1.LabelSelector, set map[string]string) bool {
	sel, err := metav1.LabelSelectorAsSelector(s)
	return err == nil && sel.Matches(labels.Set(set))
}

// peerAllows is the rule people get wrong: selectors inside one peer must both match, separate peers are alternatives.
func (c *cluster) peerAllows(policyNS string, peers []netv1.NetworkPolicyPeer, other pod) bool {
	if len(peers) == 0 {
		return true
	}
	for _, p := range peers {
		if p.IPBlock != nil {
			continue
		}
		if p.NamespaceSelector != nil {
			ns := c.objects["/namespace/"+other.ns]
			if ns == nil || !matches(p.NamespaceSelector, ns.GetLabels()) {
				continue
			}
		} else if other.ns != policyNS {
			continue
		}
		if p.PodSelector == nil || matches(p.PodSelector, other.labels) {
			return true
		}
	}
	return false
}

func portAllowed(ports []netv1.NetworkPolicyPort, dest pod, port int32, proto corev1.Protocol) bool {
	if len(ports) == 0 {
		return true
	}
	for _, p := range ports {
		if *p.Protocol != proto {
			continue
		}
		if p.Port == nil {
			return true
		}
		n, ok := portNumber(dest, *p.Port)
		if ok && (n == port || p.EndPort != nil && port >= n && port <= *p.EndPort) {
			return true
		}
	}
	return false
}

// allowed asks every policy that covers the pod in this direction; one that allows the connection is enough.
func (c *cluster) allowed(dir netv1.PolicyType, self, other pod, port int32, proto corev1.Protocol) (bool, string) {
	covered := ""
	for _, o := range c.sorted() {
		np, ok := o.(*netv1.NetworkPolicy)
		if !ok || np.Namespace != self.ns || !slices.Contains(np.Spec.PolicyTypes, dir) || !matches(&np.Spec.PodSelector, self.labels) {
			continue
		}
		covered = np.Name
		if dir == netv1.PolicyTypeIngress {
			for _, r := range np.Spec.Ingress {
				if c.peerAllows(np.Namespace, r.From, other) && portAllowed(r.Ports, self, port, proto) {
					return true, ""
				}
			}
		} else {
			for _, r := range np.Spec.Egress {
				if c.peerAllows(np.Namespace, r.To, other) && portAllowed(r.Ports, other, port, proto) {
					return true, ""
				}
			}
		}
	}
	return covered == "", covered
}

// connect opens a connection from a pod to service.namespace:port and says why it fails.
func (c *cluster) connect(from pod, target string, t int) (bool, string) {
	host, portText, ok := strings.Cut(target, ":")
	var port int32
	if _, err := fmt.Sscanf(portText, "%d", &port); !ok || err != nil {
		return false, "BAD ADDRESS: " + target
	}
	parts := strings.Split(host, ".")
	ns := from.ns
	if len(parts) > 1 {
		ns = parts[1]
	}
	dns := pod{ns: "kube-system", labels: map[string]string{"k8s-app": "kube-dns"}}
	if ok, by := c.allowed(netv1.PolicyTypeEgress, from, dns, dnsPort, corev1.ProtocolUDP); !ok {
		return false, fmt.Sprintf("DNS: policy %s does not let the pod ask for names", by)
	}
	svc, _ := c.objects[key(ns, "Service", parts[0])].(*corev1.Service)
	if svc == nil {
		return false, fmt.Sprintf("DNS: no service %s in namespace %s", parts[0], ns)
	}
	i := slices.IndexFunc(svc.Spec.Ports, func(p corev1.ServicePort) bool { return p.Port == port })
	if i < 0 {
		return false, fmt.Sprintf("TIMEOUT: the service has no port %d", port)
	}
	backends := c.selected(svc, t, true)
	if len(backends) == 0 {
		return false, "REFUSED: the service has no ready endpoint"
	}
	for _, b := range backends {
		n, found := portNumber(b, svc.Spec.Ports[i].TargetPort)
		if !found {
			return false, fmt.Sprintf("REFUSED: no container port is called %s", svc.Spec.Ports[i].TargetPort.String())
		}
		if ok, by := c.allowed(netv1.PolicyTypeEgress, from, b, n, corev1.ProtocolTCP); !ok {
			return false, "REFUSED: policy " + by + " does not let the connection out"
		}
		if ok, by := c.allowed(netv1.PolicyTypeIngress, b, from, n, corev1.ProtocolTCP); !ok {
			return false, "REFUSED: policy " + by + " does not let the connection in"
		}
		if !c.listens(b, n) {
			return false, fmt.Sprintf("REFUSED: nothing listens on port %d of the pod", n)
		}
	}
	return true, ""
}

func (c *cluster) endpoints(s *corev1.Service, t int) *corev1.Endpoints {
	e := &corev1.Endpoints{TypeMeta: metav1.TypeMeta{APIVersion: "v1", Kind: "Endpoints"},
		ObjectMeta: metav1.ObjectMeta{Name: s.Name, Namespace: s.Namespace}}
	addresses := func(ready bool) []corev1.EndpointAddress {
		var out []corev1.EndpointAddress
		for _, p := range c.selected(s, t, ready) {
			out = append(out, corev1.EndpointAddress{IP: p.ip, TargetRef: &corev1.ObjectReference{Kind: "Pod", Name: p.name, Namespace: p.ns}})
		}
		return out
	}
	sub := corev1.EndpointSubset{Addresses: addresses(true), NotReadyAddresses: addresses(false)}
	if len(sub.Addresses)+len(sub.NotReadyAddresses) == 0 {
		return e
	}
	for _, p := range s.Spec.Ports {
		n := p.TargetPort.IntVal
		if p.TargetPort.Type == intstr.String {
			for _, b := range append(c.selected(s, t, true), c.selected(s, t, false)...) {
				if x, ok := portNumber(b, p.TargetPort); ok {
					n = x
				}
			}
			if n == 0 {
				return e
			}
		}
		sub.Ports = append(sub.Ports, corev1.EndpointPort{Name: p.Name, Port: n, Protocol: p.Protocol})
	}
	e.Subsets = []corev1.EndpointSubset{sub}
	return e
}

func condition(on bool) corev1.ConditionStatus {
	if on {
		return corev1.ConditionTrue
	}
	return corev1.ConditionFalse
}

// view is the object as the API server would return it at second t.
func (c *cluster) view(o object, t int) object {
	switch v := o.(type) {
	case *appsv1.Deployment:
		d := v.DeepCopy()
		s := &d.Status
		s.ObservedGeneration = d.Generation
		for _, p := range c.podsOf(v, t) {
			s.Replicas++
			if !p.old {
				s.UpdatedReplicas++
			}
			if p.ready(t) {
				s.ReadyReplicas++
				s.AvailableReplicas++
			} else {
				s.UnavailableReplicas++
			}
		}
		s.Conditions = []appsv1.DeploymentCondition{{Type: appsv1.DeploymentAvailable, Status: condition(c.available(v, t))}}
		return d
	case *corev1.Service:
		s := v.DeepCopy()
		if s.Spec.ClusterIP == "" {
			h := hash(s.Namespace, s.Name)
			s.Spec.ClusterIP = fmt.Sprintf("10.43.%d.%d", h>>8%250, h%250+2)
			s.Spec.ClusterIPs = []string{s.Spec.ClusterIP}
		}
		return s
	case *corev1.Pod:
		for _, p := range c.pods(t) {
			if p.ns == v.Namespace && p.name == v.Name {
				return p.object(t)
			}
		}
	}
	return o
}

func (c *cluster) available(d *appsv1.Deployment, t int) bool {
	ready := 0
	for _, p := range c.podsOf(d, t) {
		if p.ready(t) {
			ready++
		}
	}
	unavailable, err := intstr.GetScaledValueFromIntOrPercent(maxUnavailable(d), int(*d.Spec.Replicas), false)
	return err == nil && ready >= int(*d.Spec.Replicas)-unavailable
}

func maxUnavailable(d *appsv1.Deployment) *intstr.IntOrString {
	if d.Spec.Strategy.RollingUpdate == nil || d.Spec.Strategy.RollingUpdate.MaxUnavailable == nil {
		return ptr(intstr.FromInt32(0))
	}
	return d.Spec.Strategy.RollingUpdate.MaxUnavailable
}

// rolledOut is what kubectl rollout status waits for: only new pods, all of them ready.
func (c *cluster) rolledOut(d *appsv1.Deployment, t int) bool {
	pods := c.podsOf(d, t)
	return !slices.ContainsFunc(pods, func(p pod) bool { return p.old || !p.ready(t) })
}

func (p pod) object(t int) *corev1.Pod {
	out := &corev1.Pod{TypeMeta: metav1.TypeMeta{APIVersion: "v1", Kind: "Pod"},
		ObjectMeta: metav1.ObjectMeta{Name: p.name, Namespace: p.ns, Labels: p.labels}, Spec: *p.spec.DeepCopy()}
	defaultRequests(&out.Spec)
	out.Status.PodIP = p.ip
	out.Status.Phase = corev1.PodRunning
	if !p.ready(t) && p.trouble == "" {
		out.Status.Phase = corev1.PodPending
	}
	out.Status.Conditions = []corev1.PodCondition{{Type: corev1.PodReady, Status: condition(p.ready(t))}}
	for _, k := range p.spec.Containers {
		out.Status.ContainerStatuses = append(out.Status.ContainerStatuses, corev1.ContainerStatus{Name: k.Name, Image: k.Image, Ready: p.ready(t)})
	}
	return out
}
