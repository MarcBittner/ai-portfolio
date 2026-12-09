// Package harden finds supply-chain risks in a workflow or Dockerfile, fixes them and gates every edit.
package harden

import (
	"errors"
	"fmt"
	"regexp"
	"strings"

	"gopkg.in/yaml.v3"
)

type Finding struct {
	Rule     string `json:"rule"`
	Severity string `json:"severity"`
	Line     int    `json:"line"`
	Message  string `json:"message"`
	Fix      string `json:"fix"` // "model", "rule" or "human"
	job      string
	step     int
}

const (
	Workflow   = "workflow"
	Dockerfile = "dockerfile"
)

var (
	shaRe = regexp.MustCompile(`^[0-9a-f]{40}$`)
	exprs = regexp.MustCompile(`\$\{\{\s*(.*?)\s*\}\}`)
	// Event fields an outside contributor can write.
	untrustedRe = regexp.MustCompile(`^(github\.head_ref|github\.event\..*(title|body|message|head\.ref|head\.label|page_name|email|name))$`)
	pipeShellRe = regexp.MustCompile(`(curl|wget)\b[^\n|]*\|\s*(sudo\s+)?(ba|z)?sh\b`)
	agentRe     = regexp.MustCompile(`(?i)(agent|claude|codex|aider|llm)`)
	secretRe    = regexp.MustCompile(`(?i)^(ENV|ARG)\s+\S*(TOKEN|SECRET|PASSWORD|API_KEY)\S*[ =]\S+`)
)

// Pins are commit SHAs resolved with git ls-remote; the model is never trusted to supply one.
var Pins = map[string]struct{ SHA, Tag string }{
	"actions/checkout":         {"11d5960a326750d5838078e36cf38b85af677262", "v4"},
	"actions/setup-node":       {"49933ea5288caeca8642d1e84afbd3f7d6820020", "v4"},
	"actions/setup-go":         {"40f1582b2485089dde7abd97c1529aa768e1baff", "v5"},
	"actions/cache":            {"0057852bfaa89a56745cba8c7296529d2fc39830", "v4"},
	"actions/upload-artifact":  {"ea165f8d65b6e75b540449e92b4886f43607fa02", "v4"},
	"docker/login-action":      {"c94ce9fb468520275223c153574b00df6fe4bcc9", "v3"},
	"docker/build-push-action": {"10e90e3645eae34f1e60eeb005ba3a3d33f178e8", "v6"},
}

func Kind(src string) string {
	if regexp.MustCompile(`(?m)^jobs:`).MatchString(src) {
		return Workflow
	}
	return Dockerfile
}

func Scan(src string) ([]Finding, error) {
	if Kind(src) == Workflow {
		return scanWorkflow(src)
	}
	return scanDocker(src)
}

type step struct {
	job   string
	index int
	node  *yaml.Node
}

type workflow struct {
	root  *yaml.Node
	jobs  []string
	steps []step
}

func field(m *yaml.Node, key string) *yaml.Node {
	if m == nil || m.Kind != yaml.MappingNode {
		return nil
	}
	for i := 0; i+1 < len(m.Content); i += 2 {
		if m.Content[i].Value == key {
			return m.Content[i+1]
		}
	}
	return nil
}

func scalar(m *yaml.Node, key string) string {
	if n := field(m, key); n != nil {
		return n.Value
	}
	return ""
}

func parse(src string) (workflow, error) {
	var doc yaml.Node
	var w workflow
	if err := yaml.Unmarshal([]byte(src), &doc); err != nil || len(doc.Content) == 0 {
		return w, errors.New("not valid YAML")
	}
	w.root = doc.Content[0]
	jobs := field(w.root, "jobs")
	if jobs == nil || jobs.Kind != yaml.MappingNode {
		return w, errors.New("workflow has no jobs")
	}
	for i := 0; i+1 < len(jobs.Content); i += 2 {
		name := jobs.Content[i].Value
		w.jobs = append(w.jobs, name)
		if s := field(jobs.Content[i+1], "steps"); s != nil {
			for n, node := range s.Content {
				w.steps = append(w.steps, step{name, n, node})
			}
		}
	}
	return w, nil
}

func untrusted(text string) []string {
	var out []string
	for _, m := range exprs.FindAllStringSubmatch(text, -1) {
		if untrustedRe.MatchString(m[1]) {
			out = append(out, m[1])
		}
	}
	return out
}

func isAgent(s *yaml.Node) bool {
	return field(field(s, "with"), "prompt") != nil && agentRe.MatchString(scalar(s, "uses")) ||
		agentRe.MatchString(scalar(s, "run")) && strings.Contains(scalar(s, "run"), " -p ")
}

func scanWorkflow(src string) ([]Finding, error) {
	w, err := parse(src)
	if err != nil {
		return nil, err
	}
	var out []Finding
	perms := field(w.root, "permissions")
	if perms == nil {
		out = append(out, Finding{Rule: "broad-permissions", Severity: "high", Line: 1, Fix: "rule", Message: "no top-level permissions: the job token gets the repository default"})
	} else if perms.Value == "write-all" {
		out = append(out, Finding{Rule: "broad-permissions", Severity: "high", Line: perms.Line, Fix: "rule", Message: "permissions: write-all"})
	}
	prTarget := false
	if on := field(w.root, "on"); on != nil {
		prTarget = on.Value == "pull_request_target" || field(on, "pull_request_target") != nil
		for _, c := range on.Content {
			prTarget = prTarget || c.Value == "pull_request_target"
		}
	}
	for _, s := range w.steps {
		add := func(rule, sev, fix string, line int, msg string) {
			out = append(out, Finding{Rule: rule, Severity: sev, Fix: fix, Line: line, Message: msg, job: s.job, step: s.index})
		}
		if u := field(s.node, "uses"); u != nil && !strings.HasPrefix(u.Value, "./") && !strings.HasPrefix(u.Value, "docker://") {
			name, ref, _ := strings.Cut(u.Value, "@")
			if !shaRe.MatchString(ref) {
				if _, ok := Pins[name]; ok {
					add("unpinned-action", "medium", "rule", u.Line, u.Value+" is a movable tag")
				} else {
					add("unpinned-action", "medium", "human", u.Line, u.Value+" is a movable tag and not in the reviewed pin list")
				}
			}
		}
		run := scalar(s.node, "run")
		if v := untrusted(scalar(field(s.node, "with"), "prompt") + "\n" + run); isAgent(s.node) && len(v) > 0 {
			add("agent-prompt-injection", "critical", "model", s.node.Line, "outside text ("+v[0]+") is pasted into an AI agent's instructions")
		} else if v := untrusted(run); len(v) > 0 {
			add("script-injection", "critical", "model", s.node.Line, "${{ "+v[0]+" }} is expanded into the shell script before it runs")
		}
		if pipeShellRe.MatchString(run) {
			add("pipe-to-shell", "high", "human", s.node.Line, "downloads a script and runs it unverified; needs a checksum a person has reviewed")
		}
		if ref := scalar(field(s.node, "with"), "ref"); prTarget && strings.Contains(ref, "pull_request.head") {
			add("untrusted-checkout", "critical", "human", s.node.Line, "pull_request_target checks out the contributor's code with a privileged token")
		}
	}
	return out, nil
}

type instruction struct {
	line int
	text string
}

func instructions(src string) []instruction {
	var out []instruction
	cont := false
	for i, l := range strings.Split(src, "\n") {
		t := strings.TrimSpace(l)
		if t == "" || strings.HasPrefix(t, "#") {
			continue
		}
		joined := strings.TrimSpace(strings.TrimSuffix(t, `\`))
		if cont {
			out[len(out)-1].text += " " + joined
		} else {
			out = append(out, instruction{i + 1, joined})
		}
		cont = strings.HasSuffix(t, `\`)
	}
	return out
}

// minimalBase reports whether an image is on the approved list for a final stage.
func minimalBase(image string) bool {
	return strings.HasPrefix(image, "gcr.io/distroless/") || image == "scratch"
}

func scanDocker(src string) ([]Finding, error) {
	ins := instructions(src)
	var out []Finding
	stages := map[string]bool{}
	final, user := instruction{}, ""
	for _, in := range ins {
		f := strings.Fields(in.text)
		add := func(rule, sev, fix, msg string) {
			out = append(out, Finding{Rule: rule, Severity: sev, Fix: fix, Line: in.line, Message: msg})
		}
		switch strings.ToUpper(f[0]) {
		case "FROM":
			if len(f) < 2 {
				return nil, errors.New("FROM without an image")
			}
			img := f[1]
			last := img[strings.LastIndex(img, "/")+1:]
			if !stages[img] && !minimalBase(img) && (!strings.ContainsAny(last, ":@") || strings.HasSuffix(img, ":latest")) {
				add("floating-base", "medium", "model", img+" has no fixed version")
			}
			if len(f) == 4 {
				stages[f[3]] = true
			}
			final, user = in, ""
		case "USER":
			if len(f) > 1 {
				user = f[1]
			}
		case "ADD":
			if len(f) > 1 && strings.HasPrefix(f[1], "http") {
				add("remote-add", "high", "human", "ADD from a URL has no integrity check")
			}
		case "RUN":
			if pipeShellRe.MatchString(in.text) {
				add("pipe-to-shell", "high", "human", "downloads a script and runs it unverified")
			}
		case "ENV", "ARG":
			if secretRe.MatchString(in.text) {
				add("baked-secret", "critical", "human", "a credential is written into the image history; rotate it")
			}
		}
	}
	if final.text == "" {
		return nil, errors.New("neither a workflow (jobs:) nor a Dockerfile (FROM)")
	}
	image := strings.Fields(final.text)[1]
	if !minimalBase(image) {
		out = append(out, Finding{Rule: "full-os-runtime", Severity: "medium", Line: final.line, Fix: "model", Message: fmt.Sprintf("the shipped stage %s carries a shell and package manager", image)})
	}
	if user == "" && !strings.Contains(image, "nonroot") || user == "root" || user == "0" {
		out = append(out, Finding{Rule: "runs-as-root", Severity: "high", Line: final.line, Fix: "model", Message: "the container runs as root"})
	}
	return out, nil
}
