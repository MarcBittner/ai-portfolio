package audit

import (
	"fmt"
	"maps"
	"slices"
	"strconv"
	"strings"

	appsv1 "k8s.io/api/apps/v1"
	corev1 "k8s.io/api/core/v1"
	"k8s.io/apimachinery/pkg/api/resource"
	"sigs.k8s.io/yaml"
)

// Goal is one thing the task text asks for, written as something that can be observed.
type Goal struct {
	Name      string    `json:"name"`
	Reach     *Route    `json:"reach,omitempty"`
	Blocked   *Route    `json:"blocked,omitempty"`
	Ready     *Ready    `json:"ready,omitempty"`
	Resource  *Resource `json:"resource,omitempty"`
	Unchanged string    `json:"unchanged,omitempty"`
}

// Route is a connection from the pods of a deployment to service.namespace:port.
type Route struct {
	From string `json:"from"`
	To   string `json:"to"`
}

// Ready wants this many pods of the current version, all ready.
type Ready struct {
	Workload string `json:"workload"`
	Replicas int32  `json:"replicas"`
}

// Resource wants an amount, however it is spelt.
type Resource struct {
	Container string `json:"container"`
	Field     string `json:"field"`
	Equals    string `json:"equals"`
}

type goalFile struct {
	Goals []Goal `json:"goals"`
	Facts Facts  `json:"facts"`
}

// GoalResult says whether a solution does one of the things asked for.
type GoalResult struct {
	Name string `json:"name"`
	Met  bool   `json:"met"`
	Why  string `json:"why"`
}

func parseGoals(text string) (goalFile, error) {
	var f goalFile
	if err := yaml.UnmarshalStrict([]byte(text), &f); err != nil {
		return f, fmt.Errorf("the goals cannot be read, write a list under `goals:`: %s", tidy(err))
	}
	if len(f.Goals) == 0 {
		return f, fmt.Errorf("the goals are empty: write down at least one thing the task asks for")
	}
	for i, g := range f.Goals {
		n := 0
		for _, set := range []bool{g.Reach != nil, g.Blocked != nil, g.Ready != nil, g.Resource != nil, g.Unchanged != ""} {
			if set {
				n++
			}
		}
		if g.Name == "" || n != 1 {
			return f, fmt.Errorf("goal %d needs a name and exactly one of reach, blocked, ready, resource, unchanged", i+1)
		}
		var ref string
		switch {
		case g.Reach != nil:
			ref = g.Reach.From
		case g.Blocked != nil:
			ref = g.Blocked.From
		case g.Ready != nil:
			ref = g.Ready.Workload
		case g.Resource != nil:
			ref = g.Resource.Container
			if i := strings.LastIndex(ref, "/"); i > 0 {
				ref = ref[:i]
			}
			if _, err := resource.ParseQuantity(g.Resource.Equals); err != nil {
				return f, fmt.Errorf("goal %q: %q is not an amount", g.Name, g.Resource.Equals)
			}
			if _, _, ok := field(g.Resource.Field); !ok {
				return f, fmt.Errorf("goal %q: field must be limits.memory, limits.cpu, requests.memory or requests.cpu", g.Name)
			}
		}
		if ref != "" && (strings.Count(ref, "/") != 2 || strings.Split(ref, "/")[1] != "deployment") {
			return f, fmt.Errorf("goal %q: write the workload as namespace/deployment/name", g.Name)
		}
		if p := strings.Split(g.Unchanged, "/"); g.Unchanged != "" && (len(p) != 3 || p[1] != "deployment" && p[1] != "networkpolicy") {
			return f, fmt.Errorf("goal %q: write the object as namespace/deployment/name or namespace/networkpolicy/name", g.Name)
		}
	}
	return f, nil
}

func field(name string) (limits bool, res corev1.ResourceName, ok bool) {
	part, r, _ := strings.Cut(name, ".")
	return part == "limits", corev1.ResourceName(r), (part == "limits" || part == "requests") && (r == "memory" || r == "cpu")
}

// knows refuses goals and facts about things that do not exist. Without it a typing mistake in a blocked goal would count as met.
func (c *cluster) knows(f goalFile) error {
	for _, g := range f.Goals {
		r := g.Reach
		if g.Blocked != nil {
			r = g.Blocked
		}
		if r == nil {
			continue
		}
		host, portText, _ := strings.Cut(r.To, ":")
		port, err := strconv.Atoi(portText)
		parts := strings.Split(host, ".")
		if err != nil || len(parts) < 2 {
			return fmt.Errorf("goal %q: write the target as service.namespace:port, not %q", g.Name, r.To)
		}
		svc, _ := c.objects[key(parts[1], "Service", parts[0])].(*corev1.Service)
		if svc == nil {
			return fmt.Errorf("goal %q: there is no Service %s in namespace %s", g.Name, parts[0], parts[1])
		}
		if !slices.ContainsFunc(svc.Spec.Ports, func(p corev1.ServicePort) bool { return int(p.Port) == port }) && g.Blocked != nil {
			return fmt.Errorf("goal %q: the Service %s has no port %d, so the connection fails with or without a solution", g.Name, parts[0], port)
		}
	}
	for _, id := range append(slices.Sorted(maps.Keys(f.Facts.Memory)), slices.Sorted(maps.Keys(f.Facts.Listens))...) {
		i := strings.LastIndex(id, "/")
		d, _ := c.objects[id[:max(i, 0)]].(*appsv1.Deployment)
		if d == nil || !slices.ContainsFunc(d.Spec.Template.Spec.Containers, func(k corev1.Container) bool { return k.Name == id[i+1:] }) {
			return fmt.Errorf("the facts name %s, but there is no such container. Write namespace/deployment/name/container", id)
		}
	}
	return nil
}

// noClient explains why no connection check can be offered: the pods a goal starts from have no program that opens one.
func (c *cluster) noClient(goals []Goal) string {
	for _, g := range goals {
		r := g.Reach
		if g.Blocked != nil {
			r = g.Blocked
		}
		if r == nil {
			continue
		}
		if d, _ := c.objects[r.From].(*appsv1.Deployment); d != nil && !hasClient(d.Spec.Template.Spec, "") {
			return fmt.Sprintf(" A check has to open the connection, but %s has no known program for that. Add a pod with the agnhost image to the start state and test from there.", r.From)
		}
	}
	return ""
}

func (c *cluster) judge(goals []Goal) ([]GoalResult, bool) {
	all := true
	var out []GoalResult
	for _, g := range goals {
		met, why := c.met(g)
		all = all && met
		out = append(out, GoalResult{g.Name, met, why})
	}
	return out, all
}

func (c *cluster) met(g Goal) (bool, string) {
	switch {
	case g.Reach != nil:
		return c.route(*g.Reach)
	case g.Blocked != nil:
		open, why := c.route(*g.Blocked)
		if open {
			return false, fmt.Sprintf("%s can still connect to %s", g.Blocked.From, g.Blocked.To)
		}
		return !strings.HasPrefix(why, "no "), why
	case g.Ready != nil:
		d, _ := c.objects[g.Ready.Workload].(*appsv1.Deployment)
		if d == nil {
			return false, "no deployment " + g.Ready.Workload
		}
		if *d.Spec.Replicas != g.Ready.Replicas {
			return false, fmt.Sprintf("%d replicas are asked for, not %d", *d.Spec.Replicas, g.Ready.Replicas)
		}
		for _, p := range c.podsOf(d, settled) {
			if !p.old && !p.ready(settled) {
				return false, p.trouble
			}
		}
		return true, fmt.Sprintf("%d pods of the current version are ready", g.Ready.Replicas)
	case g.Resource != nil:
		return c.amount(*g.Resource)
	default:
		was, is := c.before[g.Unchanged], c.objects[g.Unchanged]
		if was == nil || is == nil {
			return false, "no object " + g.Unchanged
		}
		if !sameSpec(was, is) {
			return false, g.Unchanged + " was changed"
		}
		return true, g.Unchanged + " is as it was"
	}
}

func (c *cluster) route(r Route) (bool, string) {
	d, _ := c.objects[r.From].(*appsv1.Deployment)
	if d == nil {
		return false, "no deployment " + r.From
	}
	for _, p := range c.podsOf(d, settled) {
		if p.ready(settled) {
			ok, why := c.connect(p, r.To, settled)
			if ok {
				why = r.From + " connects to " + r.To
			}
			return ok, why
		}
	}
	return false, "no pod of " + r.From + " is ready"
}

func (c *cluster) amount(r Resource) (bool, string) {
	i := strings.LastIndex(r.Container, "/")
	d, _ := c.objects[r.Container[:i]].(*appsv1.Deployment)
	if d == nil {
		return false, "no deployment " + r.Container[:i]
	}
	limits, res, _ := field(r.Field)
	for _, k := range d.Spec.Template.Spec.Containers {
		if k.Name != r.Container[i+1:] {
			continue
		}
		list := k.Resources.Requests
		if limits {
			list = k.Resources.Limits
		}
		got, ok := list[res]
		if !ok {
			return false, r.Field + " is not set"
		}
		want := resource.MustParse(r.Equals)
		return got.Cmp(want) == 0, r.Field + " is " + got.String()
	}
	return false, "no container " + r.Container
}

// checksFor writes a goal as commands that observe it, for a grader that forgot it.
func checksFor(g Goal) []Check {
	split := func(ref string) (string, string) {
		p := strings.Split(ref, "/")
		return p[0], p[2]
	}
	connect := func(r Route, exit int) []Check {
		ns, name := split(r.From)
		return []Check{{Name: g.Name, Run: fmt.Sprintf("kubectl exec -n %s deploy/%s -- /agnhost connect %s --timeout=2s", ns, name, r.To), Exit: &exit}}
	}
	switch {
	case g.Reach != nil:
		return connect(*g.Reach, 0)
	case g.Blocked != nil:
		return connect(*g.Blocked, 1)
	case g.Ready != nil:
		ns, name := split(g.Ready.Workload)
		return []Check{
			{Name: g.Name, Run: fmt.Sprintf("kubectl rollout status deployment/%s -n %s --timeout=90s", name, ns), Exit: ptr(0)},
			{Name: g.Name + " (count)", Run: fmt.Sprintf("kubectl get deployment %s -n %s -o jsonpath='{.status.readyReplicas}'", name, ns),
				Expect: ptr(fmt.Sprint(g.Ready.Replicas))},
		}
	case g.Resource != nil:
		p := strings.Split(g.Resource.Container, "/")
		return []Check{{Name: g.Name, Run: fmt.Sprintf(`kubectl get deployment %s -n %s -o jsonpath='{.spec.template.spec.containers[?(@.name=="%s")].resources.%s}'`,
			p[2], p[0], p[3], g.Resource.Field), Expect: ptr(canonical(g.Resource.Equals))}}
	default:
		p := strings.Split(g.Unchanged, "/")
		return []Check{{Name: g.Name, Run: fmt.Sprintf("kubectl get %s %s -n %s -o jsonpath='{.metadata.generation}'", p[1], p[2], p[0]), Expect: ptr("1")}}
	}
}

// canonical is the spelling the API server gives back: 1024Mi is stored and read as 1Gi.
func canonical(amount string) string {
	q, err := resource.ParseQuantity(amount)
	if err != nil {
		return amount
	}
	b, err := q.MarshalJSON()
	if err != nil {
		return amount
	}
	return strings.Trim(string(b), `"`)
}
