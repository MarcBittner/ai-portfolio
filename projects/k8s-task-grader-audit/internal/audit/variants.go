package audit

import (
	"encoding/json"
	"fmt"
	"maps"
	"reflect"
	"slices"
	"strings"

	"k8s.io/apimachinery/pkg/api/resource"
	"k8s.io/apimachinery/pkg/labels"
	"sigs.k8s.io/yaml"
)

// Variant is a solution somebody could hand in. Whether it is right is not assumed: the goals decide.
type Variant struct {
	Name string
	Why  string
	Docs []map[string]any
}

const maxVariants = 60

func (v Variant) yaml() string {
	var parts []string
	for _, d := range v.Docs {
		b, err := yaml.Marshal(d)
		if err != nil {
			continue
		}
		parts = append(parts, string(b))
	}
	return strings.Join(parts, "---\n")
}

func copyDocs(docs []map[string]any) []map[string]any {
	b, _ := json.Marshal(docs)
	var out []map[string]any
	_ = json.Unmarshal(b, &out)
	return out
}

func at(m any, path ...any) any {
	for _, p := range path {
		switch k := p.(type) {
		case string:
			x, ok := m.(map[string]any)
			if !ok {
				return nil
			}
			m = x[k]
		case int:
			x, ok := m.([]any)
			if !ok || k >= len(x) {
				return nil
			}
			m = x[k]
		}
	}
	return m
}

func set(m any, value any, path ...any) {
	parent := at(m, path[:len(path)-1]...)
	switch k := path[len(path)-1].(type) {
	case string:
		if x, ok := parent.(map[string]any); ok {
			if value == nil {
				delete(x, k)
			} else {
				x[k] = value
			}
		}
	case int:
		if x, ok := parent.([]any); ok && k < len(x) {
			x[k] = value
		}
	}
}

func text(v any) string { return fmt.Sprint(v) }

// spot names a place in a document the way a person would: a container by its name, not by its number.
func spot(doc map[string]any, path []any) string {
	inner := []any{"spec", "template", "spec", "containers"}
	if len(path) > len(inner)+1 && dotted(path[:len(inner)]) == dotted(inner) {
		if name, ok := at(doc, append(append([]any{}, path[:len(inner)+1]...), "name")...).(string); ok {
			return "the " + strings.TrimPrefix(dotted(path[len(inner)+1:]), "resources.") + " of " + name
		}
	}
	return strings.TrimPrefix(dotted(path), "spec.")
}

func dotted(path []any) string {
	var b strings.Builder
	for _, p := range path {
		if n, ok := p.(int); ok {
			fmt.Fprintf(&b, "[%d]", n)
			continue
		}
		if b.Len() > 0 {
			b.WriteByte('.')
		}
		b.WriteString(p.(string))
	}
	return b.String()
}

// differences lists the paths on which the solution differs from the start state.
func differences(was, is any, path []any) [][]any {
	if reflect.DeepEqual(was, is) {
		return nil
	}
	a, okA := was.(map[string]any)
	b, okB := is.(map[string]any)
	if okA && okB {
		var out [][]any
		keys := slices.Collect(maps.Keys(a))
		keys = slices.AppendSeq(keys, maps.Keys(b))
		slices.Sort(keys)
		for _, k := range slices.Compact(keys) {
			out = append(out, differences(a[k], b[k], append(slices.Clone(path), k))...)
		}
		return out
	}
	x, okA := was.([]any)
	y, okB := is.([]any)
	if okA && okB && len(x) == len(y) {
		var out [][]any
		for i := range x {
			out = append(out, differences(x[i], y[i], append(slices.Clone(path), i))...)
		}
		return out
	}
	return [][]any{path}
}

type maker struct {
	base  []map[string]any
	out   []Variant
	seen  map[string]bool
	words string // the task text and the start state: names in there are given to the solver
}

func (m *maker) add(name, why string, change func(docs []map[string]any) []map[string]any) {
	docs := change(copyDocs(m.base))
	v := Variant{name, why, docs}
	id := v.yaml()
	if len(m.out) >= maxVariants || m.seen[id] {
		return
	}
	m.seen[id] = true
	m.out = append(m.out, v)
}

// edit changes one document of the reference.
func (m *maker) edit(i int, name, why string, change func(doc map[string]any)) {
	m.add(name, why, func(docs []map[string]any) []map[string]any {
		change(docs[i])
		return docs
	})
}

// variants derives other spellings, partial work and typical mistakes from the reference solution.
func variants(start []object, reference []object, ref []map[string]any, words string) []Variant {
	m := &maker{base: ref, seen: map[string]bool{Variant{Docs: copyDocs(ref)}.yaml(): true}, words: words}
	existing := map[string]object{}
	for _, o := range start {
		existing[keyOf(o)] = o
	}
	for i, doc := range ref {
		o := reference[i]
		name := label(o)
		if was := existing[keyOf(o)]; was != nil {
			old, now := toMap(was), toMap(o)
			diffs := differences(old["spec"], now["spec"], []any{"spec"})
			diffs = append(diffs, differences(old["data"], now["data"], []any{"data"})...)
			// Undone in the author's own text, so the rest of the document stays as it was written.
			for _, p := range diffs {
				if at(doc, p[:len(p)-1]...) == nil {
					continue
				}
				m.edit(i, "Leaves "+spot(doc, p)+" as it was", "Partial work: one of the changes is missing.", func(d map[string]any) { set(d, at(old, p...), p...) })
			}
			m.without(i, name)
		} else {
			m.without(i, name)
			if n := o.GetName(); !strings.Contains(words, n) {
				m.edit(i, "Gives "+name+" another name", "The task text does not ask for a name, so the solver has to pick one.",
					func(d map[string]any) { set(d, "solution-"+n, "metadata", "name") })
			}
		}
		m.edit(i, "Adds a label of its own to "+name, "An extra label on the object changes nothing.", func(d map[string]any) {
			if at(d, "metadata", "labels") == nil {
				set(d, map[string]any{}, "metadata", "labels")
			}
			set(d, "solver", "metadata", "labels", "written-by")
		})
		switch o.GetObjectKind().GroupVersionKind().Kind {
		case "NetworkPolicy":
			m.policy(i, doc)
		case "Service":
			m.service(i, doc, o, start, reference)
		case "Deployment":
			m.deployment(i, doc, existing[keyOf(o)])
		}
	}
	return m.out
}

func (m *maker) without(i int, name string) {
	if len(m.base) == 1 {
		return // the same as handing in nothing
	}
	m.add("Leaves out "+name, "Partial work: one object is missing.", func(docs []map[string]any) []map[string]any {
		return slices.Delete(docs, i, i+1)
	})
}

// expressions rewrites matchLabels as matchExpressions, which select the same things.
func expressions(node any) bool {
	changed := false
	switch v := node.(type) {
	case map[string]any:
		if ls, ok := v["matchLabels"].(map[string]any); ok && len(ls) > 0 {
			list, _ := v["matchExpressions"].([]any)
			for _, k := range slices.Sorted(maps.Keys(ls)) {
				list = append(list, map[string]any{"key": k, "operator": "In", "values": []any{ls[k]}})
			}
			delete(v, "matchLabels")
			v["matchExpressions"] = list
			changed = true
		}
		for _, k := range slices.Sorted(maps.Keys(v)) {
			changed = expressions(v[k]) || changed
		}
	case []any:
		for _, x := range v {
			changed = expressions(x) || changed
		}
	}
	return changed
}

func (m *maker) policy(i int, doc map[string]any) {
	m.edit(i, "Uses matchExpressions instead of matchLabels", "Both forms select the same pods.", func(d map[string]any) { expressions(d["spec"]) })
	for _, dir := range [][2]string{{"ingress", "from"}, {"egress", "to"}} {
		rules, _ := at(doc, "spec", dir[0]).([]any)
		for r := range rules {
			peers, _ := at(rules, r, dir[1]).([]any)
			if len(peers) > 0 {
				m.edit(i, fmt.Sprintf("Has no %q list", dir[1]), "Without the list the rule lets everybody through on that port.", func(d map[string]any) { set(d, nil, "spec", dir[0], r, dir[1]) })
			}
			for p := range peers {
				path := []any{"spec", dir[0], r, dir[1], p}
				if at(peers, p, "namespaceSelector") == nil || at(peers, p, "podSelector") == nil {
					continue
				}
				m.edit(i, "Splits namespace and pod label into two peers",
					"One dash too many. Two separate peers mean the whole namespace, or pods with that label in the policy's own namespace.",
					func(d map[string]any) {
						peer := at(d, path...).(map[string]any)
						list := at(d, path[:4]...).([]any)
						split := slices.Replace(slices.Clone(list), p, p+1, any(map[string]any{"namespaceSelector": peer["namespaceSelector"]}),
							any(map[string]any{"podSelector": peer["podSelector"]}))
						set(d, split, path[:4]...)
					})
				m.edit(i, "Forgets the namespace of the peer", "Without a namespaceSelector the pod label counts only in the policy's own namespace.",
					func(d map[string]any) { set(d, nil, append(slices.Clone(path), "namespaceSelector")...) })
				m.edit(i, "Lets in the whole namespace", "The pod label is missing.", func(d map[string]any) { set(d, nil, append(slices.Clone(path), "podSelector")...) })
			}
		}
	}
}

func (m *maker) service(i int, doc map[string]any, o object, start, reference []object) {
	sel, _ := at(doc, "spec", "selector").(map[string]any)
	templates := map[string]map[string]any{}
	for _, d := range append(slices.Clone(start), reference...) {
		if d.GetObjectKind().GroupVersionKind().Kind == "Deployment" && d.GetNamespace() == o.GetNamespace() {
			templates[d.GetName()] = at(toMap(d), "spec", "template").(map[string]any)
		}
	}
	chosen := func(sel map[string]any) []string {
		var out []string
		want := labels.Set{}
		for k, v := range sel {
			want[k] = text(v)
		}
		for _, n := range slices.Sorted(maps.Keys(templates)) {
			have := labels.Set{}
			ls, _ := at(templates[n], "metadata", "labels").(map[string]any)
			for k, v := range ls {
				have[k] = text(v)
			}
			if len(want) > 0 && want.AsSelector().Matches(have) {
				out = append(out, n)
			}
		}
		return out
	}
	mine := chosen(sel)
	if len(mine) == 1 {
		ls, _ := at(templates[mine[0]], "metadata", "labels").(map[string]any)
		for _, k := range slices.Sorted(maps.Keys(ls)) {
			other := map[string]any{k: ls[k]}
			if _, used := sel[k]; !used && slices.Equal(chosen(other), mine) {
				m.edit(i, "Selects the pods by their label "+k, "The label is on the same pods and on no others.", func(d map[string]any) { set(d, other, "spec", "selector") })
			}
		}
	}
	ports, _ := at(doc, "spec", "ports").([]any)
	for p := range ports {
		target := at(ports, p, "targetPort")
		n, isNumber := target.(float64)
		if !isNumber {
			continue
		}
		m.edit(i, fmt.Sprintf("Sends traffic to port %d instead of %d", int(n)+1, int(n)), "A typing mistake: no program listens there.",
			func(d map[string]any) { set(d, n+1, "spec", "ports", p, "targetPort") })
		if len(mine) != 1 {
			continue
		}
		containers, _ := at(templates[mine[0]], "spec", "containers").([]any)
		for c := range containers {
			named, _ := at(containers, c, "ports").([]any)
			for x := range named {
				if name := at(named, x, "name"); name != nil && at(named, x, "containerPort") == target {
					m.edit(i, "Uses the port name "+text(name)+" instead of the number", "The container calls that port by this name.",
						func(d map[string]any) { set(d, name, "spec", "ports", p, "targetPort") })
				}
			}
		}
	}
}

func (m *maker) deployment(i int, doc map[string]any, was object) {
	path := []any{"spec", "template", "spec", "containers"}
	containers, _ := at(doc, path...).([]any)
	if len(containers) > 1 {
		m.edit(i, "Lists the containers in another order", "The order of containers has no meaning.", func(d map[string]any) {
			list := at(d, path...).([]any)
			slices.Reverse(list)
		})
	}
	for c := range containers {
		given := at(doc, append(slices.Clone(path), c, "resources")...)
		if was == nil || given == nil || reflect.DeepEqual(at(toMap(was), append(slices.Clone(path), c, "resources")...), given) {
			continue
		}
		limit := append(slices.Clone(path), c, "resources", "limits", "memory")
		if q, err := resource.ParseQuantity(text(at(doc, limit...))); err == nil && q.Value() > 1 && !reflect.DeepEqual(at(toMap(was), limit...), at(doc, limit...)) {
			half := resource.NewQuantity(q.Value()/2, resource.BinarySI).String()
			m.edit(i, "Sets the limits.memory of "+text(at(containers, c, "name"))+" to "+half, "Half of what the reference gives.", func(d map[string]any) { set(d, half, limit...) })
		}
		for n := range containers {
			if n != c {
				m.edit(i, fmt.Sprintf("Gives %s the resources of %s as well", text(at(containers, n, "name")), text(at(containers, c, "name"))),
					"The change also reaches a container that nobody asked to change.", func(d map[string]any) { set(d, given, append(slices.Clone(path), n, "resources")...) })
			}
		}
	}
	m.edit(i, "Scales the deployment to zero", "No pod runs, so none can fail.", func(d map[string]any) { set(d, float64(0), "spec", "replicas") })
	for c := range containers {
		for _, part := range []string{"limits", "requests"} {
			for _, res := range []string{"memory", "cpu"} {
				p := append(slices.Clone(path), c, "resources", part, res)
				amount := at(doc, p...)
				if amount == nil {
					continue
				}
				if other := respell(text(amount)); other != "" {
					m.edit(i, fmt.Sprintf("Writes the %s of %s as %s", dotted(p[6:]), text(at(containers, c, "name")), other), "The same amount in another unit.",
						func(d map[string]any) { set(d, other, p...) })
				}
			}
		}
	}
}

// respell writes an amount in another unit with the same value.
func respell(amount string) string {
	var n int
	var unit string
	if _, err := fmt.Sscanf(amount, "%d%s", &n, &unit); err != nil && unit != "" || n == 0 {
		return ""
	}
	switch {
	case unit == "Mi" && n%256 == 0:
		return fmt.Sprintf("%gGi", float64(n)/1024)
	case unit == "Mi":
		return fmt.Sprintf("%dKi", n*1024)
	case unit == "Gi":
		return fmt.Sprintf("%dMi", n*1024)
	case unit == "m" && n%100 == 0:
		return fmt.Sprintf("%d.%d", n/1000, n%1000/100)
	case unit == "":
		return fmt.Sprintf("%dm", n*1000)
	}
	return ""
}
