package env

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"strings"
)

type Module struct {
	Name string            `json:"name"`
	Tool string            `json:"tool"`
	Does string            `json:"does"`
	Vars map[string]string `json:"vars"`
}

// Finding blocks the plan until it is resolved; Fix is a spec change that was re-checked.
type Finding struct {
	Code   string `json:"code"`
	Detail string `json:"detail"`
	Fix    string `json:"fix"`
}

type Plan struct {
	Modules  []Module  `json:"modules"`
	Findings []Finding `json:"findings"`
	Hash     string    `json:"hash"`
	Ready    bool      `json:"ready"`
}

var regions = map[string]map[string][]string{
	"aws": {"us": {"us-east-1", "us-west-2"}, "eu": {"eu-west-1", "eu-central-1"}},
	"gcp": {"us": {"us-central1", "us-east1"}, "eu": {"europe-west1", "europe-west4"}},
}

func regionArea(region string) string {
	switch {
	case strings.HasPrefix(region, "us-"):
		return "us"
	case strings.HasPrefix(region, "eu-"), strings.HasPrefix(region, "europe-"):
		return "eu"
	}
	return "other"
}

// Nodes is one node per 500 peak requests a second, never fewer than three for zone spread.
func Nodes(rps int) int {
	return max(3, (rps+499)/500)
}

func has(in Intake, code string) bool {
	for _, a := range in.Covered {
		if a.Code == code {
			return true
		}
	}
	return false
}

func regulated(s Spec) bool {
	for _, c := range s.Compliance {
		if c == "PCI" || c == "HIPAA" {
			return true
		}
	}
	return false
}

func Build(in Intake) Plan {
	s := in.Spec
	p := Plan{Modules: []Module{}, Findings: []Finding{}}
	add := func(code, detail, fix string) { p.Findings = append(p.Findings, Finding{code, detail, fix}) }
	if len(in.Questions) > 0 {
		add("MISSING_INPUT", fmt.Sprintf("%d discovery question(s) are unanswered.", len(in.Questions)), "Send the questions below to the customer.")
	}
	if s.Cloud != "" && s.Region != "" {
		area := regionArea(s.Region)
		isGCP := !strings.Contains(s.Region[strings.Index(s.Region, "-")+1:], "-")
		if isGCP != (s.Cloud == "gcp") {
			add("REGION_CLOUD_MISMATCH", fmt.Sprintf("Region %s does not exist on %s.", s.Region, s.Cloud), "Pick a "+s.Cloud+" region.")
		}
		if s.Residency != "" && area != s.Residency {
			add("RESIDENCY", fmt.Sprintf("Data must stay in the %s but the region is %s.", strings.ToUpper(s.Residency), s.Region), "Use "+regions[s.Cloud][s.Residency][0]+".")
		}
	}
	if regulated(s) && s.Model == MultiTenant && has(in, "CUSTOMER_KEYS") {
		add("KEYS_NEED_DEDICATED", "Customer-managed keys for regulated data are only offered on a dedicated deployment.", "Move to "+Dedicated+".")
	}
	for _, a := range in.Refused {
		add(a.Code, "Asked: \""+a.Sentence+"\"", a.Answer)
	}

	mod := func(name, tool, does string, vars map[string]string) {
		p.Modules = append(p.Modules, Module{name, tool, does, vars})
	}
	retention := "90"
	if regulated(s) {
		retention = "365"
	}
	key := "platform"
	if has(in, "CUSTOMER_KEYS") || (regulated(s) && s.Model == Dedicated) {
		key = "customer"
	}
	nodes := fmt.Sprint(Nodes(s.PeakRPS))
	if s.Model == MultiTenant {
		mod("tenant-namespace", "helm", "Namespace, quota and service account in a shared cluster", map[string]string{"region": s.Region})
		mod("guardrails", "terraform", "Secrets, default-deny network policy, audit log", map[string]string{"kms_key": key, "audit_retention_days": retention})
		mod("tenant-data", "terraform", "Database schema, role and message topics for this tenant", map[string]string{"engine": "postgresql+kafka"})
	} else {
		access := "customer-approved, 60 minutes"
		mod("access", "terraform", "Install role in the customer account with a permission boundary", map[string]string{"cloud": s.Cloud, "support_access": access, "sso": map[bool]string{true: "saml", false: "none"}[has(in, "SSO")]})
		mod("network", "terraform", "Private VPC, subnets in three zones, egress allowlist", map[string]string{"region": s.Region, "private_connectivity": fmt.Sprint(has(in, "PRIVATE_CONNECTIVITY"))})
		mod("guardrails", "terraform", "Secrets, default-deny network policy, audit log", map[string]string{"kms_key": key, "audit_retention_days": retention})
		mod("cluster", "terraform", map[string]string{"aws": "EKS", "gcp": "GKE"}[s.Cloud]+" cluster and node pools", map[string]string{"kubernetes": s.Kubernetes, "nodes": nodes})
		if s.GPU {
			mod("gpu-pool", "terraform", "GPU node pool for inference, scales to zero", map[string]string{"min": "0", "max": "4"})
		}
		mod("mesh", "helm", "Service mesh with mutual TLS between services", map[string]string{"mtls": "strict"})
		mod("datastores", "terraform", "PostgreSQL and Kafka, encrypted, with backups", map[string]string{"kms_key": key, "backup_days": "35"})
		mod("platform-services", "helm", "The product's services, synced by GitOps", map[string]string{"replicas": fmt.Sprint(max(3, Nodes(s.PeakRPS)/2))})
	}
	sink := "platform"
	if has(in, "AUDIT_EXPORT") {
		sink = "customer"
	}
	mod("observability", "helm", "Metrics, logs and alerts", map[string]string{"audit_sink": sink})
	mod("synthetics", "helm", "End-to-end probe that gates go-live and every upgrade", map[string]string{"error_limit_pct": "1.0"})

	b, _ := json.Marshal([]any{s, p.Modules})
	sum := sha256.Sum256(b)
	p.Hash = hex.EncodeToString(sum[:6])
	p.Ready = len(p.Findings) == 0
	return p
}

// Command is the CLI line that applies one module.
func Command(m Module) string {
	if m.Tool == "helm" {
		return "helm upgrade --install " + m.Name + " charts/" + m.Name + " -f env.yaml"
	}
	return "tofu apply -target=module." + strings.ReplaceAll(m.Name, "-", "_")
}
