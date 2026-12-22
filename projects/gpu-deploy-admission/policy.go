package main

import (
	"encoding/json"
	"fmt"
	"strings"
)

type obj = map[string]any

type Rule struct {
	ID    string `json:"id"`
	Title string `json:"title"`
	Class string `json:"class"`
	Paved bool   `json:"paveable"`
}

var rules = []Rule{
	{"signed-image", "Image has provenance signed by the trusted builder", "Supply chain", false},
	{"pinned-digest", "Image is pinned to a digest", "Supply chain", true},
	{"hardened", "Non-root, no escalation, no capabilities, default seccomp", "Hardened baseline", true},
	{"no-token", "No Kubernetes API token mounted in the pod", "Workload identity", true},
	{"no-privileged", "No privileged containers or added capabilities", "Workload isolation", false},
	{"no-host", "No host paths, host network or host process space", "Workload isolation", false},
	{"gpu-scheduler", "GPUs come from the scheduler, never from environment variables", "GPU isolation", false},
	{"tenant-boundary", "Pod stays in its own tenant namespace and is placed by the scheduler", "Tenant boundary", false},
}

type Finding struct {
	Rule   string `json:"rule"`
	Where  string `json:"where"`
	Why    string `json:"why"`
	Fix    string `json:"fix"`
	ByRoad bool   `json:"fixedByPlatform"`
}

type Verdict struct {
	Allowed  bool      `json:"allowed"`
	Findings []Finding `json:"findings"`
}

type Settings struct {
	// Road lists the rules the platform applies by mutation; Off lists rules removed to see which attacks then succeed.
	Road map[string]bool `json:"road"`
	Off  map[string]bool `json:"off"`
}

func get(m obj, path ...string) any {
	var v any = m
	for _, p := range path {
		o, ok := v.(obj)
		if !ok {
			return nil
		}
		v = o[p]
	}
	return v
}

func child(m obj, key string) obj {
	c, ok := m[key].(obj)
	if !ok {
		c = obj{}
		m[key] = c
	}
	return c
}

func str(v any) string { s, _ := v.(string); return s }

func list(v any) []any { l, _ := v.([]any); return l }

func podOf(doc obj) (meta, spec obj, err error) {
	switch str(doc["kind"]) {
	case "Pod":
		spec, _ = doc["spec"].(obj)
		meta, _ = doc["metadata"].(obj)
	case "Deployment", "Job", "StatefulSet", "DaemonSet":
		spec, _ = get(doc, "spec", "template", "spec").(obj)
		meta, _ = doc["metadata"].(obj)
	default:
		return nil, nil, fmt.Errorf("kind %q is not one this policy understands, so it is refused", str(doc["kind"]))
	}
	if spec == nil || meta == nil || len(list(spec["containers"])) == 0 {
		return nil, nil, fmt.Errorf("the manifest needs metadata and at least one container")
	}
	return meta, spec, nil
}

type container struct {
	where string
	c     obj
}

func containers(spec obj) ([]container, error) {
	var out []container
	for _, field := range []string{"initContainers", "containers", "ephemeralContainers"} {
		for i, v := range list(spec[field]) {
			c, ok := v.(obj)
			if !ok {
				return nil, fmt.Errorf("%s[%d] is not an object", field, i)
			}
			out = append(out, container{fmt.Sprintf("%s[%d] %s", field, i, str(c["name"])), c})
		}
	}
	return out, nil
}

func clone(doc obj) obj {
	b, _ := json.Marshal(doc)
	var out obj
	_ = json.Unmarshal(b, &out)
	return out
}

func gpuEnv(c obj) string {
	for _, v := range list(c["env"]) {
		if e, ok := v.(obj); ok && strings.HasPrefix(str(e["name"]), "NVIDIA_") {
			return str(e["name"])
		}
	}
	return ""
}

func hardenedGap(spec, c obj) string {
	sc, _ := c["securityContext"].(obj)
	pod, _ := spec["securityContext"].(obj)
	pick := func(k string) any {
		if v, ok := sc[k]; ok {
			return v
		}
		return pod[k]
	}
	var gaps []string
	if pick("runAsNonRoot") != true {
		gaps = append(gaps, "may run as root")
	}
	if u, ok := pick("runAsUser").(float64); ok && u == 0 {
		gaps = append(gaps, "runs as user 0")
	} else if u, ok := pick("runAsUser").(int); ok && u == 0 {
		gaps = append(gaps, "runs as user 0")
	}
	if sc["allowPrivilegeEscalation"] != false {
		gaps = append(gaps, "can escalate privileges")
	}
	dropped := false
	for _, v := range list(get(sc, "capabilities", "drop")) {
		dropped = dropped || v == "ALL"
	}
	if !dropped {
		gaps = append(gaps, "keeps default capabilities")
	}
	if t := str(get(obj{"v": pick("seccompProfile")}, "v", "type")); t != "RuntimeDefault" && t != "Localhost" {
		gaps = append(gaps, "no seccomp profile")
	}
	return strings.Join(gaps, ", ")
}

// pave applies one rule to the object in place, the same change the mutating webhook returns.
func pave(rule string, spec obj, cs []container) {
	switch rule {
	case "pinned-digest":
		for _, x := range cs {
			repo, tag, digest := splitImage(str(x.c["image"]))
			if digest != "" {
				continue
			}
			if d, ok := resolve(repo, tag); ok {
				x.c["image"] = repo + "@" + d
			}
		}
	case "hardened":
		for _, x := range cs {
			sc := child(x.c, "securityContext")
			sc["runAsNonRoot"] = true
			if u := fmt.Sprint(sc["runAsUser"]); u == "0" {
				delete(sc, "runAsUser")
			}
			sc["allowPrivilegeEscalation"] = false
			child(sc, "capabilities")["drop"] = []any{"ALL"}
			if _, ok := sc["seccompProfile"]; !ok || str(get(sc, "seccompProfile", "type")) == "Unconfined" {
				sc["seccompProfile"] = obj{"type": "RuntimeDefault"}
			}
		}
		if ps, ok := spec["securityContext"].(obj); ok && fmt.Sprint(ps["runAsUser"]) == "0" {
			delete(ps, "runAsUser")
		}
	case "no-token":
		spec["automountServiceAccountToken"] = false
	}
}

func check(rule string, meta, spec obj, cs []container) []Finding {
	var out []Finding
	add := func(where, why, fix string) {
		out = append(out, Finding{Rule: rule, Where: where, Why: why, Fix: fix})
	}
	switch rule {
	case "signed-image":
		for _, x := range cs {
			repo, tag, digest := splitImage(str(x.c["image"]))
			if digest == "" {
				d, ok := resolve(repo, tag)
				if !ok {
					add(x.where, "tag "+str(x.c["image"])+" resolves to nothing the trusted builder signed", "Build it in CI so the trusted builder signs it, then deploy that digest.")
					continue
				}
				digest = d
			}
			if why := provenance(repo, digest); why != "" {
				add(x.where, why, "Build it in CI so the trusted builder signs it, then deploy that digest.")
			}
		}
	case "pinned-digest":
		for _, x := range cs {
			repo, tag, digest := splitImage(str(x.c["image"]))
			if digest != "" {
				continue
			}
			fix := "Reference the image as " + repo + "@sha256:..."
			if d, ok := resolve(repo, tag); ok {
				fix = "Use " + repo + "@" + d
			}
			add(x.where, "a tag can be moved after review", fix)
		}
	case "hardened":
		for _, x := range cs {
			if g := hardenedGap(spec, x.c); g != "" {
				add(x.where, g, "Set runAsNonRoot, allowPrivilegeEscalation: false, drop ALL capabilities and seccomp RuntimeDefault.")
			}
		}
	case "no-token":
		if spec["automountServiceAccountToken"] != false {
			add("pod", "a compromised container can call the Kubernetes API", "Set automountServiceAccountToken: false.")
		}
	case "no-privileged":
		for _, x := range cs {
			if get(x.c, "securityContext", "privileged") == true {
				add(x.where, "privileged: true gives the container the node, and every tenant on it", "Remove privileged. Ask for the one device or capability through the platform.")
			}
			if a := list(get(x.c, "securityContext", "capabilities", "add")); len(a) > 0 {
				add(x.where, fmt.Sprintf("adds capabilities %v", a), "Remove capabilities.add.")
			}
		}
	case "no-host":
		for _, k := range []string{"hostNetwork", "hostPID", "hostIPC"} {
			if spec[k] == true {
				add("pod", k+" shares the node with the workload", "Remove "+k+".")
			}
		}
		for _, v := range list(spec["volumes"]) {
			if vol, ok := v.(obj); ok && vol["hostPath"] != nil {
				add("volume "+str(vol["name"]), "mounts "+str(get(vol, "hostPath", "path"))+" from the node", "Use a PersistentVolumeClaim or emptyDir.")
			}
		}
	case "gpu-scheduler":
		for _, x := range cs {
			if n := gpuEnv(x.c); n != "" {
				add(x.where, n+" can expose GPUs allocated to other tenants", "Remove it and request nvidia.com/gpu under resources.limits.")
			}
			if len(list(x.c["envFrom"])) > 0 {
				add(x.where, "envFrom can inject NVIDIA_VISIBLE_DEVICES without it showing in the manifest", "List each variable under env.")
			}
		}
	case "tenant-boundary":
		team := str(get(meta, "labels", "team"))
		if ns := str(meta["namespace"]); team == "" || ns != "tenant-"+team {
			add("metadata", fmt.Sprintf("team %q is deploying into namespace %q", team, ns), "Label the workload with your team and deploy into tenant-<team>.")
		}
		if str(spec["nodeName"]) != "" {
			add("pod", "nodeName skips the scheduler and its tenant placement rules", "Remove nodeName.")
		}
	}
	return out
}

// Evaluate mutates a copy with the paved-road rules, then judges what would actually run.
func Evaluate(doc obj, s Settings) (Verdict, obj, error) {
	out := clone(doc)
	meta, spec, err := podOf(out)
	if err != nil {
		return Verdict{}, nil, err
	}
	cs, err := containers(spec)
	if err != nil {
		return Verdict{}, nil, err
	}
	v := Verdict{Allowed: true, Findings: []Finding{}}
	for _, r := range rules {
		if s.Off[r.ID] {
			continue
		}
		if r.Paved && s.Road[r.ID] {
			before := check(r.ID, meta, spec, cs)
			pave(r.ID, spec, cs)
			after := check(r.ID, meta, spec, cs)
			for _, f := range before {
				if !still(after, f.Where) {
					f.ByRoad = true
					v.Findings = append(v.Findings, f)
				}
			}
		}
		for _, f := range check(r.ID, meta, spec, cs) {
			v.Allowed = false
			v.Findings = append(v.Findings, f)
		}
	}
	return v, out, nil
}

func still(fs []Finding, where string) bool {
	for _, f := range fs {
		if f.Where == where {
			return true
		}
	}
	return false
}

// Compliant is the manifest a team can copy: every paveable rule applied and every other problem removed.
func Compliant(doc obj) (obj, error) {
	out := clone(doc)
	meta, spec, err := podOf(out)
	if err != nil {
		return nil, err
	}
	cs, err := containers(spec)
	if err != nil {
		return nil, err
	}
	team := str(get(meta, "labels", "team"))
	if team != "" {
		meta["namespace"] = "tenant-" + team
	}
	for _, k := range []string{"hostNetwork", "hostPID", "hostIPC", "nodeName"} {
		delete(spec, k)
	}
	for _, v := range list(spec["volumes"]) {
		if vol, ok := v.(obj); ok && vol["hostPath"] != nil {
			delete(vol, "hostPath")
			vol["emptyDir"] = obj{}
		}
	}
	for _, x := range cs {
		if sc, ok := x.c["securityContext"].(obj); ok {
			delete(sc, "privileged")
			if caps, ok := sc["capabilities"].(obj); ok {
				delete(caps, "add")
			}
		}
		delete(x.c, "envFrom")
		var env []any
		hadGPU := false
		for _, v := range list(x.c["env"]) {
			if e, ok := v.(obj); ok && strings.HasPrefix(str(e["name"]), "NVIDIA_") {
				hadGPU = true
				continue
			}
			env = append(env, v)
		}
		if len(env) > 0 {
			x.c["env"] = env
		} else {
			delete(x.c, "env")
		}
		if hadGPU {
			child(child(x.c, "resources"), "limits")["nvidia.com/gpu"] = 1
		}
	}
	for _, id := range []string{"pinned-digest", "hardened", "no-token"} {
		pave(id, spec, cs)
	}
	return out, nil
}
