// Package env turns a customer's discovery notes into one environment spec built only from standard modules.
package env

import (
	"regexp"
	"strconv"
	"strings"
)

const (
	Dedicated   = "dedicated-byoc"
	MultiTenant = "multi-tenant"
)

type Spec struct {
	Cloud      string   `json:"cloud"`
	Model      string   `json:"model"`
	Region     string   `json:"region"`
	Residency  string   `json:"residency"`
	Compliance []string `json:"compliance"`
	Kubernetes string   `json:"kubernetes"`
	PeakRPS    int      `json:"peakRps"`
	GPU        bool     `json:"gpu"`
}

// Evidence is the sentence of the notes a field or request was read from.
type Evidence struct {
	Field    string `json:"field"`
	Value    string `json:"value"`
	Sentence string `json:"sentence"`
}

type Intake struct {
	Spec      Spec       `json:"spec"`
	Evidence  []Evidence `json:"evidence"`
	Questions []string   `json:"questions"`
	Covered   []Ask      `json:"covered"`
	Features  []Ask      `json:"features"`
	Refused   []Ask      `json:"refused"`
}

// Ask is one thing the customer requested and how the platform answers it.
type Ask struct {
	Code     string `json:"code"`
	Sentence string `json:"sentence"`
	Answer   string `json:"answer"`
}

type rule struct {
	code, answer string
	re           *regexp.Regexp
}

func r(code, expr, answer string) rule {
	return rule{code, answer, regexp.MustCompile(`(?i)` + expr)}
}

var refused = []rule{
	r("PUBLIC_ENDPOINT", `public (endpoint|load balancer|ip|access to the (database|cluster))`, "Not offered. The data plane stays private; use the private connectivity module."),
	r("STANDING_ACCESS", `(standing|permanent|always.on) (admin|root|access)`, "Not offered. Support access is a time-boxed role the customer approves, and every session is logged."),
	r("NO_AUDIT_LOG", `(disable|turn off|no) audit log`, "Not offered. Audit logging is part of the guardrail module and cannot be removed."),
}

var covered = []rule{
	r("PRIVATE_CONNECTIVITY", `private ?link|private service connect|private connectivity`, "network module: private_connectivity = true"),
	r("CUSTOMER_KEYS", `(customer.managed|our own|bring our own) (encryption )?(key|kms)`, "guardrails module: kms_key = customer"),
	r("AUDIT_EXPORT", `(export|ship|stream|send).{0,30}(audit|logs).{0,30}(siem|splunk|bucket)|siem`, "observability chart: audit_sink = customer"),
	r("SSO", `\bsaml\b|\bsso\b|single sign.on`, "access module: sso = saml"),
}

var (
	sentenceRe = regexp.MustCompile(`[^.!?\n]+(?:\.[0-9][^.!?\n]*)*[.!?]?`)
	regionRe   = regexp.MustCompile(`\b(us|eu|europe|ap|asia)-[a-z]+-?[0-9]\b`)
	k8sRe      = regexp.MustCompile(`(?i)(?:kubernetes|k8s)[^0-9]{0,20}(1\.[0-9]{2})`)
	rpsRe      = regexp.MustCompile(`(?i)([0-9][0-9,]*)\s*(?:requests?\s*(?:per|a|/)\s*sec(?:ond)?|rps)`)
	requestRe  = regexp.MustCompile(`(?i)\b(need|needs|require|requires|must|want|wants|asks? for)\b`)
	awsRe      = regexp.MustCompile(`(?i)\baws\b|amazon`)
	gcpRe      = regexp.MustCompile(`(?i)\bgcp\b|google cloud`)
	dedRe      = regexp.MustCompile(`(?i)byoc|(our|their) own (aws |gcp |cloud )?(account|project)|dedicated|single.tenant`)
	multiRe    = regexp.MustCompile(`(?i)multi.tenant|shared (platform|cluster|environment|saas)`)
	euRe       = regexp.MustCompile(`(?i)\b(in the eu|inside the eu|eu residency|eu data|gdpr)\b`)
	usRe       = regexp.MustCompile(`(?i)\b(in the us|inside the us|us residency|us data)\b`)
	gpuRe      = regexp.MustCompile(`(?i)\bgpu|inference`)
)

var complianceRes = []struct {
	name string
	re   *regexp.Regexp
}{
	{"PCI", regexp.MustCompile(`(?i)\bpci\b`)},
	{"HIPAA", regexp.MustCompile(`(?i)\bhipaa\b`)},
	{"SOC 2", regexp.MustCompile(`(?i)\bsoc ?2\b`)},
}

// DefaultKubernetes is the version new environments start on when the notes name none.
const DefaultKubernetes = "1.30"

func Sentences(notes string) []string {
	var out []string
	for _, s := range sentenceRe.FindAllString(notes, -1) {
		if s = strings.TrimSpace(s); s != "" {
			out = append(out, s)
		}
	}
	return out
}

// Read extracts the spec with text rules; every field keeps the sentence it came from.
func Read(notes string) Intake {
	in := Intake{Spec: Spec{Compliance: []string{}}, Evidence: []Evidence{}, Questions: []string{}, Covered: []Ask{}, Features: []Ask{}, Refused: []Ask{}}
	set := func(field, value, sentence string) {
		in.Evidence = append(in.Evidence, Evidence{field, value, sentence})
	}
	seen := map[string]bool{}
	for _, s := range Sentences(notes) {
		sp := &in.Spec
		if sp.Cloud == "" {
			if awsRe.MatchString(s) {
				sp.Cloud = "aws"
				set("cloud", "aws", s)
			} else if gcpRe.MatchString(s) {
				sp.Cloud = "gcp"
				set("cloud", "gcp", s)
			}
		}
		if sp.Model == "" {
			if multiRe.MatchString(s) {
				sp.Model = MultiTenant
				set("deployment model", MultiTenant, s)
			} else if dedRe.MatchString(s) {
				sp.Model = Dedicated
				set("deployment model", Dedicated, s)
			}
		}
		if m := regionRe.FindString(s); m != "" && sp.Region == "" {
			sp.Region = m
			set("region", m, s)
		}
		if sp.Residency == "" {
			if euRe.MatchString(s) {
				sp.Residency = "eu"
				set("data residency", "eu", s)
			} else if usRe.MatchString(s) {
				sp.Residency = "us"
				set("data residency", "us", s)
			}
		}
		for _, c := range complianceRes {
			if c.re.MatchString(s) && !seen[c.name] {
				seen[c.name] = true
				sp.Compliance = append(sp.Compliance, c.name)
				set("compliance", c.name, s)
			}
		}
		if m := k8sRe.FindStringSubmatch(s); m != nil && sp.Kubernetes == "" {
			sp.Kubernetes = m[1]
			set("kubernetes", m[1], s)
		}
		if m := rpsRe.FindStringSubmatch(s); m != nil && sp.PeakRPS == 0 {
			sp.PeakRPS, _ = strconv.Atoi(strings.ReplaceAll(m[1], ",", ""))
			set("peak requests per second", strconv.Itoa(sp.PeakRPS), s)
		}
		if gpuRe.MatchString(s) && !sp.GPU {
			sp.GPU = true
			set("gpu inference", "yes", s)
		}

		matched := false
		for _, x := range refused {
			if x.re.MatchString(s) {
				matched = true
				if !seen[x.code] {
					seen[x.code] = true
					in.Refused = append(in.Refused, Ask{x.code, s, x.answer})
				}
			}
		}
		for _, x := range covered {
			if x.re.MatchString(s) {
				matched = true
				if !seen[x.code] {
					seen[x.code] = true
					in.Covered = append(in.Covered, Ask{x.code, s, x.answer})
				}
			}
		}
		// A request no module covers becomes platform work for every customer, never a one-off fork.
		if !matched && requestRe.MatchString(s) && !describesSpec(s) {
			in.Features = append(in.Features, Ask{"FEATURE_REQUEST", s, "No standard module covers this. Scope it as a module option all environments can use."})
		}
	}
	if in.Spec.Cloud == "" {
		in.Questions = append(in.Questions, "Which cloud will this run in, AWS or GCP?")
	}
	if in.Spec.Model == "" {
		in.Questions = append(in.Questions, "Dedicated deployment in your own account, or the multi-tenant platform?")
	}
	if in.Spec.Region == "" {
		in.Questions = append(in.Questions, "Which region?")
	}
	if in.Spec.PeakRPS == 0 {
		in.Questions = append(in.Questions, "What peak requests per second should we size for?")
	}
	if in.Spec.Kubernetes == "" {
		in.Spec.Kubernetes = DefaultKubernetes
	}
	return in
}

func describesSpec(s string) bool {
	for _, re := range []*regexp.Regexp{awsRe, gcpRe, dedRe, multiRe, regionRe, euRe, usRe, k8sRe, rpsRe, gpuRe} {
		if re.MatchString(s) {
			return true
		}
	}
	for _, c := range complianceRes {
		if c.re.MatchString(s) {
			return true
		}
	}
	return false
}
