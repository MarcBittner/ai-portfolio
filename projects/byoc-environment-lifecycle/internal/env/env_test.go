package env

import "testing"

func TestReadKeepsEvidenceAndSortsRequests(t *testing.T) {
	in := Read("Dedicated in our own AWS account in us-east-1 on Kubernetes 1.29. PCI scope. 4,000 requests per second. We need PrivateLink. We need a weekly cost report.")
	s := in.Spec
	if s.Cloud != "aws" || s.Model != Dedicated || s.Region != "us-east-1" || s.PeakRPS != 4000 || s.Kubernetes != "1.29" {
		t.Fatalf("%+v", s)
	}
	if len(in.Covered) != 1 || len(in.Features) != 1 || len(in.Questions) != 0 {
		t.Fatalf("%+v", in)
	}
	for _, e := range in.Evidence {
		if e.Sentence == "" {
			t.Fatalf("no evidence for %s", e.Field)
		}
	}
}

func TestRegulatedDedicatedGetsCustomerKeyAndLongRetention(t *testing.T) {
	p := Build(Read("BYOC on AWS in us-east-1, HIPAA, 900 rps."))
	for _, m := range p.Modules {
		if m.Name == "guardrails" {
			if m.Vars["kms_key"] != "customer" || m.Vars["audit_retention_days"] != "365" {
				t.Fatalf("%v", m.Vars)
			}
			return
		}
	}
	t.Fatal("no guardrails module")
}

func TestEveryDeploymentHasGuardrailsAndSynthetics(t *testing.T) {
	for _, n := range []string{"BYOC on AWS in us-east-1, 900 rps.", "Multi-tenant on GCP in us-east1, 90 rps."} {
		got := map[string]bool{}
		for _, m := range Build(Read(n)).Modules {
			got[m.Name] = true
		}
		if !got["guardrails"] || !got["synthetics"] {
			t.Fatalf("%s: %v", n, got)
		}
	}
}

func TestNodes(t *testing.T) {
	if Nodes(0) != 3 || Nodes(1500) != 3 || Nodes(1501) != 4 || Nodes(4000) != 8 {
		t.Fatal("sizing changed")
	}
}
