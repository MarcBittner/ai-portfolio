// Package eval scores the intake rules and guardrails against hand-labelled discovery notes.
package eval

import (
	"slices"
	"strings"

	"envlife/internal/env"
)

type Case struct {
	ID       string
	Notes    string
	Cloud    string
	Model    string
	Region   string
	Findings []string
	Covered  []string
	Features int
}

type Class struct {
	Class   string `json:"class"`
	Correct int    `json:"correct"`
	Total   int    `json:"total"`
}

type Report struct {
	Cases   int      `json:"cases"`
	Classes []Class  `json:"classes"`
	Misses  []string `json:"misses"`
	Pass    bool     `json:"pass"`
}

const d, m = env.Dedicated, env.MultiTenant

var Cases = []Case{
	{"bank-byoc", "We want a dedicated deployment in our own AWS account in us-east-1. We are PCI scope. Peak is 4,000 requests per second. We need PrivateLink.", "aws", d, "us-east-1", nil, []string{"PRIVATE_CONNECTIVITY"}, 0},
	{"health-eu", "BYOC on GCP in us-central1. Patient data must stay in the EU. HIPAA applies. 900 rps.", "gcp", d, "us-central1", []string{"RESIDENCY"}, nil, 0},
	{"retail-shared", "The shared SaaS is fine. AWS, us-west-2, about 300 requests per second. We need SAML single sign-on.", "aws", m, "us-west-2", nil, []string{"SSO"}, 0},
	{"public-ask", "Dedicated, AWS, eu-west-1, 1000 rps. We need a public endpoint on the database.", "aws", d, "eu-west-1", []string{"PUBLIC_ENDPOINT"}, nil, 0},
	{"standing-access", "Single-tenant on Google Cloud in europe-west4, 2000 rps. Give your engineers permanent admin so support is fast.", "gcp", d, "europe-west4", []string{"STANDING_ACCESS"}, nil, 0},
	{"no-audit", "AWS BYOC, us-east-1, 500 rps. Please turn off audit logs to save money.", "aws", d, "us-east-1", []string{"NO_AUDIT_LOG"}, nil, 0},
	{"siem", "Dedicated deployment on AWS in us-west-2 at 1500 rps. Export audit logs to our SIEM. We want our own KMS key.", "aws", d, "us-west-2", nil, []string{"AUDIT_EXPORT", "CUSTOMER_KEYS"}, 0},
	{"new-feature", "BYOC in our own GCP project, us-east1, 700 rps. We need a weekly cost report per business unit.", "gcp", d, "us-east1", nil, nil, 1},
	{"wrong-region", "Dedicated on GCP in us-east-1 for 800 rps.", "gcp", d, "us-east-1", []string{"REGION_CLOUD_MISMATCH"}, nil, 0},
	{"shared-keys", "Multi-tenant on AWS in us-east-1, 200 rps, HIPAA. We need our own encryption key.", "aws", m, "us-east-1", []string{"KEYS_NEED_DEDICATED"}, []string{"CUSTOMER_KEYS"}, 0},
	{"vague", "We are excited to get started and want it soon.", "", "", "", []string{"MISSING_INPUT"}, nil, 1},
	{"clean-gcp", "Dedicated environment on GCP in europe-west1, EU residency, SOC 2, 3000 requests per second, with model inference on GPUs.", "gcp", d, "europe-west1", nil, nil, 0},
}

func Run() Report {
	rep := Report{Cases: len(Cases), Misses: []string{}}
	cls := []Class{{Class: "cloud"}, {Class: "deployment model"}, {Class: "region"}, {Class: "blocking findings"}, {Class: "covered requests"}, {Class: "new feature requests"}}
	for _, c := range Cases {
		in := env.Read(c.Notes)
		p := env.Build(in)
		var found, cov []string
		for _, f := range p.Findings {
			found = append(found, f.Code)
		}
		for _, a := range in.Covered {
			cov = append(cov, a.Code)
		}
		ok := []bool{in.Spec.Cloud == c.Cloud, in.Spec.Model == c.Model, in.Spec.Region == c.Region, same(found, c.Findings), same(cov, c.Covered), len(in.Features) == c.Features}
		for i, good := range ok {
			cls[i].Total++
			if good {
				cls[i].Correct++
			} else {
				rep.Misses = append(rep.Misses, c.ID+": "+cls[i].Class+" (found "+strings.Join(found, ",")+"; covered "+strings.Join(cov, ",")+")")
			}
		}
	}
	rep.Classes = cls
	rep.Pass = len(rep.Misses) == 0
	return rep
}

func same(a, b []string) bool {
	a, b = slices.Clone(a), slices.Clone(b)
	slices.Sort(a)
	slices.Sort(b)
	return slices.Equal(a, b)
}
