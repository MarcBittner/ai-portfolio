package preflight

import (
	"regexp"
	"slices"
	"strings"
)

// deps lists what each workload waits for: a failure travels from the right-hand side to the left.
var deps = map[string][]string{
	"postgres":       nil,
	"otel-collector": nil,
	"artifacts":      nil,
	"migrator":       {"postgres"},
	"api":            {"migrator"},
	"web":            {"api"},
	"scheduler":      {"api"},
	"dispatcher":     {"scheduler", "artifacts"},
}

// signatures say which log text is consistent with which check.
var signatures = map[string]*regexp.Regexp{
	"UPGRADE_PATH":  regexp.MustCompile(`(?i)relation .* does not exist|schema version`),
	"KUBE_VERSION":  regexp.MustCompile(`(?i)no matches for kind`),
	"IMAGE_MIRROR":  regexp.MustCompile(`(?i)ImagePullBackOff|manifest unknown|failed to pull`),
	"PRIVATE_CA":    regexp.MustCompile(`(?i)x509|unknown authority`),
	"STORAGE_CLASS": regexp.MustCompile(`(?i)unbound .*PersistentVolumeClaim|storageclass.* not found`),
	"POD_SECURITY":  regexp.MustCompile(`(?i)violates PodSecurity`),
	"CAPACITY":      regexp.MustCompile(`(?i)Insufficient memory`),
	"OTLP_ENDPOINT": regexp.MustCompile(`(?i)otlp.*(timeout|deadline|no such host)`),
}

type Cause struct {
	Component string   `json:"component"`
	State     string   `json:"state"`
	Log       string   `json:"log"`
	Code      string   `json:"code"`
	Title     string   `json:"title"`
	Action    string   `json:"action"`
	Symptoms  []string `json:"symptoms"`
}

// Diagnose splits the failed workloads into root causes and symptoms. A root either has its own evidence (its log matches a
// failed check) or has nothing failing upstream; one without evidence stays unexplained.
func Diagnose(rollout []Status, found []Finding) []Cause {
	bad := map[string]bool{}
	for _, s := range rollout {
		bad[s.Component] = !s.Healthy
	}
	var upstreamBad func(string) bool
	upstreamBad = func(c string) bool {
		return slices.ContainsFunc(deps[c], func(d string) bool { return bad[d] || upstreamBad(d) })
	}
	var reaches func(from, to string) bool
	reaches = func(from, to string) bool {
		return slices.ContainsFunc(deps[from], func(d string) bool { return d == to || reaches(d, to) })
	}
	explain := func(s Status) (Finding, bool) {
		for _, f := range found {
			if re := signatures[f.Code]; re != nil && re.MatchString(s.Log) && (f.Component == s.Component || sharedCause(f.Code)) {
				return f, true
			}
		}
		return Finding{}, false
	}
	root := map[string]bool{}
	for _, s := range rollout {
		_, own := explain(s)
		root[s.Component] = !s.Healthy && (own || !upstreamBad(s.Component))
	}
	var out []Cause
	for _, s := range rollout {
		if !root[s.Component] {
			continue
		}
		c := Cause{Component: s.Component, State: s.State, Log: s.Log, Symptoms: []string{},
			Title:  "No check explains this failure",
			Action: "Send the support bundle to the vendor. The log does not match any fact recorded about the cluster."}
		if f, ok := explain(s); ok {
			c.Code, c.Title, c.Action = f.Code, f.Title, f.Action
		}
		for _, o := range rollout {
			if !o.Healthy && !root[o.Component] && reaches(o.Component, s.Component) {
				c.Symptoms = append(c.Symptoms, o.Component+": "+strings.TrimSpace(o.State))
			}
		}
		out = append(out, c)
	}
	return out
}

// sharedCause marks cluster-wide faults that can surface in any workload.
func sharedCause(code string) bool {
	switch code {
	case "IMAGE_MIRROR", "PRIVATE_CA", "POD_SECURITY", "CAPACITY", "KUBE_VERSION":
		return true
	}
	return false
}
