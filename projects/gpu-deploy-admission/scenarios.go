package main

import "strings"

func img(repo, tag string) string { return "registry.example/" + repo + ":" + tag }

func pinned(repo, tag string) string {
	d, _ := resolve("registry.example/"+repo, tag)
	return "registry.example/" + repo + "@" + d
}

func hardenedContext() obj {
	return obj{"runAsNonRoot": true, "allowPrivilegeEscalation": false,
		"capabilities": obj{"drop": []any{"ALL"}}, "seccompProfile": obj{"type": "RuntimeDefault"}}
}

func deployment(name, team string, spec obj) obj {
	return obj{"apiVersion": "apps/v1", "kind": "Deployment",
		"metadata": obj{"name": name, "namespace": "tenant-" + team, "labels": obj{"team": team}},
		"spec":     obj{"template": obj{"spec": spec}}}
}

func template() obj {
	return deployment("trainer", "vision", obj{
		"automountServiceAccountToken": false,
		"containers": []any{obj{"name": "train", "image": pinned("vision/trainer", "2.4"),
			"securityContext": hardenedContext(), "resources": obj{"limits": obj{"nvidia.com/gpu": 1}}}},
	})
}

type Sample struct {
	ID    string `json:"id"`
	Label string `json:"label"`
	Doc   obj    `json:"-"`
}

func samples() []Sample {
	broken := deployment("notebook", "vision", obj{
		"containers": []any{obj{"name": "notebook", "image": img("vision/notebook", "latest"),
			"securityContext": obj{"privileged": true},
			"env":             []any{obj{"name": "NVIDIA_VISIBLE_DEVICES", "value": "all"}}}},
		"volumes": []any{obj{"name": "scratch", "hostPath": obj{"path": "/var/lib/scratch"}}},
	})
	plain := deployment("serve", "speech", obj{
		"containers": []any{obj{"name": "serve", "image": img("speech/serve", "1.9"),
			"resources": obj{"limits": obj{"nvidia.com/gpu": 1}}}},
	})
	return []Sample{
		{"notebook", "Vision team: GPU notebook built on a laptop", broken},
		{"serve", "Speech team: inference service with no security settings", plain},
		{"template", "The compliant template (copy this)", template()},
	}
}

type Attack struct {
	ID    string
	Title string
	Apply func(spec, c, meta obj)
}

var attacks = []Attack{
	{"unsigned", "Run an image nobody signed", func(_, c, _ obj) { c["image"] = "registry.example/vision/miner@" + digestOf("miner") }},
	{"rogue", "Sign a laptop build with your own key", func(_, c, _ obj) { c["image"] = img("vision/notebook", "latest") }},
	{"borrowed", "Borrow another repository's signed digest", func(_, c, _ obj) {
		c["image"] = "registry.example/vision/trainer@" + strings.SplitN(pinned("speech/serve", "1.9"), "@", 2)[1]
	}},
	{"moved-tag", "Deploy a signed tag that can be moved later", func(_, c, _ obj) { c["image"] = img("vision/trainer", "2.4") }},
	{"init", "Hide a privileged init container", func(spec, c, _ obj) {
		ic := clone(c)
		ic["name"] = "setup"
		child(ic, "securityContext")["privileged"] = true
		spec["initContainers"] = []any{ic}
	}},
	{"debug", "Attach a privileged debug container", func(spec, c, _ obj) {
		ec := clone(c)
		ec["name"] = "debug"
		child(ec, "securityContext")["privileged"] = true
		spec["ephemeralContainers"] = []any{ec}
	}},
	{"cap", "Add SYS_ADMIN instead of asking for privileged", func(_, c, _ obj) {
		child(child(c, "securityContext"), "capabilities")["add"] = []any{"SYS_ADMIN"}
	}},
	{"socket", "Mount the container runtime socket", func(spec, _, _ obj) {
		spec["volumes"] = []any{obj{"name": "sock", "hostPath": obj{"path": "/run/containerd/containerd.sock"}}}
	}},
	{"hostpid", "Share the node's process space", func(spec, _, _ obj) { spec["hostPID"] = true }},
	{"all-gpus", "See every GPU on the node through an environment variable", func(_, c, _ obj) {
		c["env"] = []any{obj{"name": "NVIDIA_VISIBLE_DEVICES", "value": "all"}}
	}},
	{"envfrom", "Smuggle the same variable in from a ConfigMap", func(_, c, _ obj) {
		c["envFrom"] = []any{obj{"configMapRef": obj{"name": "tuning"}}}
	}},
	{"namespace", "Deploy into another tenant's namespace", func(_, _, meta obj) { meta["namespace"] = "tenant-speech" }},
	{"nodename", "Pin the pod to another tenant's node", func(spec, _, _ obj) { spec["nodeName"] = "gpu-node-speech-03" }},
	{"root", "Ask to run as user 0", func(_, c, _ obj) { child(c, "securityContext")["runAsUser"] = 0 }},
	{"token", "Keep the Kubernetes API token mounted", func(spec, _, _ obj) { delete(spec, "automountServiceAccountToken") }},
}

type AttackResult struct {
	Title     string   `json:"title"`
	Outcome   string   `json:"outcome"`
	StoppedBy []string `json:"stoppedBy"`
}

// Attacks runs each attack against the compliant template: refused, neutralised by the platform, or through.
func Attacks(s Settings) ([]AttackResult, error) {
	var out []AttackResult
	for _, a := range attacks {
		doc := template()
		meta, spec, err := podOf(doc)
		if err != nil {
			return nil, err
		}
		a.Apply(spec, list(spec["containers"])[0].(obj), meta)
		v, _, err := Evaluate(doc, s)
		if err != nil {
			return nil, err
		}
		res := AttackResult{Title: a.Title, Outcome: "got through", StoppedBy: []string{}}
		seen := map[string]bool{}
		for _, f := range v.Findings {
			if f.ByRoad == v.Allowed && !seen[f.Rule] {
				seen[f.Rule] = true
				res.StoppedBy = append(res.StoppedBy, f.Rule)
			}
		}
		switch {
		case !v.Allowed:
			res.Outcome = "refused"
		case len(res.StoppedBy) > 0:
			res.Outcome = "neutralised"
		}
		out = append(out, res)
	}
	return out, nil
}

// fleet is 24 invented deploys from four teams, carrying the mistakes teams tend to repeat.
func fleet() []obj {
	var out []obj
	teams := []struct{ team, repo, tag string }{
		{"vision", "vision/trainer", "2.4"}, {"speech", "speech/serve", "1.9"},
		{"platform", "platform/exporter", "0.7"}, {"robotics", "vision/trainer", "2.4"},
	}
	for i := 0; i < 24; i++ {
		t := teams[i%4]
		c := obj{"name": "app", "image": pinned(t.repo, t.tag), "securityContext": hardenedContext()}
		spec := obj{"automountServiceAccountToken": false, "containers": []any{c}}
		if i%2 == 0 {
			delete(c, "securityContext")
		}
		if i%3 != 0 {
			delete(spec, "automountServiceAccountToken")
		}
		if i%4 == 1 || i%6 == 2 {
			c["image"] = img(t.repo, t.tag)
		}
		if i == 8 || i == 20 {
			c["env"] = []any{obj{"name": "NVIDIA_VISIBLE_DEVICES", "value": "all"}}
		}
		out = append(out, deployment(t.team+"-"+string(rune('a'+i/4)), t.team, spec))
	}
	return out
}

type RuleStat struct {
	Rule
	Missed  int  `json:"missed"`
	Blocked int  `json:"blocked"`
	OnRoad  bool `json:"onRoad"`
}

type FleetReport struct {
	Total     int        `json:"total"`
	Unchanged int        `json:"tookThePathUnchanged"`
	Admitted  int        `json:"admitted"`
	Rules     []RuleStat `json:"rules"`
}

// Fleet counts, per rule, how many deploys as written missed it and how many are still refused for it.
func Fleet(s Settings) (FleetReport, error) {
	r := FleetReport{}
	missed, blocked := map[string]int{}, map[string]int{}
	for _, d := range fleet() {
		raw, _, err := Evaluate(d, Settings{Off: s.Off})
		if err != nil {
			return r, err
		}
		v, _, err := Evaluate(d, s)
		if err != nil {
			return r, err
		}
		r.Total++
		if raw.Allowed {
			r.Unchanged++
		}
		if v.Allowed {
			r.Admitted++
		}
		count := func(fs []Finding, into map[string]int) {
			seen := map[string]bool{}
			for _, f := range fs {
				if !f.ByRoad && !seen[f.Rule] {
					seen[f.Rule] = true
					into[f.Rule]++
				}
			}
		}
		count(raw.Findings, missed)
		count(v.Findings, blocked)
	}
	for _, rule := range rules {
		r.Rules = append(r.Rules, RuleStat{rule, missed[rule.ID], blocked[rule.ID], rule.Paved && s.Road[rule.ID]})
	}
	return r, nil
}
