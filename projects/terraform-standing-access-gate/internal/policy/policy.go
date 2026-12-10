// Package policy holds the deterministic access rules. Verdicts come only from here, never from a model.
package policy

import (
	"fmt"
	"path"
	"regexp"
	"sort"
	"strings"
)

type Severity string

const (
	Critical Severity = "critical"
	High     Severity = "high"
	Medium   Severity = "medium"
	Low      Severity = "low"
)

var rank = map[Severity]int{Critical: 0, High: 1, Medium: 2, Low: 3}

type File struct {
	Path    string `json:"path"`
	Content string `json:"content"`
}

type Finding struct {
	Rule     string   `json:"rule"`
	Severity Severity `json:"severity"`
	File     string   `json:"file"`
	Line     int      `json:"line"`
	Resource string   `json:"resource"`
	Message  string   `json:"message"`
	Fix      string   `json:"fix"`
}

func (f Finding) Blocking() bool { return f.Severity == Critical || f.Severity == High }

type Report struct {
	Verdict   string    `json:"verdict"` // block | review | pass
	Findings  []Finding `json:"findings"`
	Resources []string  `json:"resources"`
}

type collector struct {
	file      string
	findings  []Finding
	resources []string
	roles     []string
}

func (c *collector) add(rule string, sev Severity, res string, line int, fix, msg string, args ...any) {
	c.findings = append(c.findings, Finding{rule, sev, c.file, line, res, fmt.Sprintf(msg, args...), fix})
}

func Lint(files []File) Report {
	c := &collector{}
	// Roles defined anywhere in the change, so a binding to one can be reviewed with it.
	for _, f := range files {
		for _, m := range roleName.FindAllStringSubmatch(f.Content, -1) {
			c.roles = append(c.roles, m[1])
		}
	}
	for _, f := range files {
		c.file = f.Path
		switch path.Ext(f.Path) {
		case ".tf":
			lintTerraform(c, f.Content)
		case ".yaml", ".yml", ".json":
			lintYAML(c, f.Content)
		default:
			c.add("PARSE", High, f.Path, 1, "Use .tf, .yaml or .json.", "unsupported file type, so it cannot be checked")
		}
		scanSecrets(c, f.Content)
	}
	sort.SliceStable(c.findings, func(i, j int) bool { return rank[c.findings[i].Severity] < rank[c.findings[j].Severity] })
	r := Report{Verdict: "pass", Findings: c.findings, Resources: c.resources}
	if r.Findings == nil {
		r.Findings = []Finding{}
	}
	for _, f := range r.Findings {
		if f.Blocking() {
			r.Verdict = "block"
			break
		}
		if f.Severity == Medium {
			r.Verdict = "review"
		}
	}
	return r
}

var roleName = regexp.MustCompile(`(?m)^kind:[ \t]*ClusterRole[ \t]*\n(?:.*\n)*?[ \t]+name:[ \t]*([\w.:-]+)`)

var secretPatterns = []*regexp.Regexp{
	regexp.MustCompile(`AKIA[0-9A-Z]{16}`),
	regexp.MustCompile(`-----BEGIN [A-Z ]*PRIVATE KEY-----`),
	regexp.MustCompile(`(?i)(password|passwd|secret_key|api[_-]?key|token)["']?\s*[:=]\s*["']([^"'$\s{}]{8,})["']`),
	regexp.MustCompile(`(?i)name:\s*\S*(PASSWORD|SECRET|TOKEN|API_KEY)\S*\s*\n\s*value:\s*["']?[^"'$\s]{8,}`),
}

func scanSecrets(c *collector, src string) {
	for _, re := range secretPatterns {
		if loc := re.FindStringIndex(src); loc != nil {
			c.add("SEC001", Critical, c.file, 1+strings.Count(src[:loc[0]], "\n"),
				"Read it from a secret manager (External Secrets, secretKeyRef) and rotate the value.",
				"a credential is written in plain text")
			return
		}
	}
}
