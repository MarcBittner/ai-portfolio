// Package stack checks a customer cloud account, plans an ML serving stack into it and keeps it matching the plan.
package stack

import (
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"slices"
	"strings"
)

type Model struct {
	Name     string `json:"name"`
	GPUs     int    `json:"gpus_per_replica"`
	Replicas int    `json:"replicas"`
}

type Account struct {
	Customer         string   `json:"customer"`
	Cloud            string   `json:"cloud"`
	Region           string   `json:"region"`
	PrivateSubnetAZs []string `json:"private_subnet_azs"`
	NATGateway       bool     `json:"nat_gateway"`
	VPCEndpoints     []string `json:"vpc_endpoints"`
	GPUQuota         int      `json:"gpu_quota"`
	InstallerActions []string `json:"installer_role_actions"`
	Encryption       string   `json:"encryption_key"`
	PublicEndpoint   bool     `json:"public_inference_endpoint"`
	MeshMTLS         string   `json:"mesh_mtls"`
	Models           []Model  `json:"models"`
}

var requiredEndpoints = []string{"ecr", "s3", "sts"}

// Parse reads an account document and rejects anything the checks could not judge.
func Parse(text []byte) (Account, error) {
	var a Account
	d := json.NewDecoder(bytes.NewReader(text))
	d.DisallowUnknownFields()
	if err := d.Decode(&a); err != nil {
		return a, fmt.Errorf("not a valid account document: %w", err)
	}
	switch {
	case a.Customer == "" || a.Region == "":
		return a, errors.New("customer and region are required")
	case a.Cloud != "aws":
		return a, errors.New("this demo plans for cloud \"aws\" only")
	case len(a.Models) == 0 || len(a.Models) > 6:
		return a, errors.New("list between 1 and 6 models")
	case a.GPUQuota < 0 || a.GPUQuota > 512:
		return a, errors.New("gpu_quota must be between 0 and 512")
	}
	seen := map[string]bool{}
	for _, m := range a.Models {
		if !validName(m.Name) || seen[m.Name] {
			return a, errors.New("model names must be unique, lower case letters, digits and dashes")
		}
		seen[m.Name] = true
		if m.GPUs < 1 || m.GPUs > 8 || m.Replicas < 1 || m.Replicas > 8 {
			return a, errors.New("gpus_per_replica and replicas must be between 1 and 8")
		}
	}
	return a, nil
}

func validName(s string) bool {
	return s != "" && len(s) <= 40 && strings.Trim(s, "abcdefghijklmnopqrstuvwxyz0123456789-") == ""
}

func (a Account) GPUsNeeded() int {
	n := 0
	for _, m := range a.Models {
		n += m.GPUs * m.Replicas
	}
	return n
}

type Check struct {
	Code   string `json:"code"`
	Title  string `json:"title"`
	Pass   bool   `json:"pass"`
	Detail string `json:"detail"`
	Fix    string `json:"fix,omitempty"`
	Owner  string `json:"owner,omitempty"`
}

const (
	customer  = "customer's cloud team"
	ourConfig = "our install config"
)

func distinct(in []string) int {
	c := slices.Clone(in)
	slices.Sort(c)
	return len(slices.Compact(c))
}

func missingEndpoints(a Account) []string {
	var out []string
	for _, e := range requiredEndpoints {
		if !slices.Contains(a.VPCEndpoints, e) {
			out = append(out, e)
		}
	}
	return out
}

func wildcards(actions []string) []string {
	var out []string
	for _, x := range actions {
		if x == "*" || x == "iam:*" || strings.HasSuffix(x, ":*") {
			out = append(out, x)
		}
	}
	return out
}

// Policy runs every pre-install check. Verdicts come from this code and nowhere else.
func Policy(a Account) []Check {
	check := func(code, title string, pass bool, ok, bad, fix, owner string) Check {
		if pass {
			return Check{Code: code, Title: title, Pass: true, Detail: ok}
		}
		return Check{Code: code, Title: title, Detail: bad, Fix: fix, Owner: owner}
	}
	azs := distinct(a.PrivateSubnetAZs)
	missing := missingEndpoints(a)
	wild := wildcards(a.InstallerActions)
	need := a.GPUsNeeded()
	return []Check{
		check("NET-AZ", "Private subnets in two zones", azs >= 2,
			fmt.Sprintf("Private subnets in %d zones.", azs), fmt.Sprintf("Private subnets in %d zone; the cluster needs 2.", azs),
			"Add a private subnet in a second zone.", customer),
		check("NET-EGRESS", "Cluster can reach images, weights and identity", a.NATGateway || len(missing) == 0,
			"A NAT gateway or all required VPC endpoints are present.", "No NAT gateway and no VPC endpoint for: "+strings.Join(missing, ", ")+".",
			"Create VPC endpoints for "+strings.Join(missing, ", ")+" so traffic stays in the VPC.", ourConfig),
		check("GPU-QUOTA", "GPU quota covers the requested models", a.GPUQuota >= need,
			fmt.Sprintf("%d GPUs needed, quota %d.", need, a.GPUQuota), fmt.Sprintf("%d GPUs needed, quota is %d.", need, a.GPUQuota),
			fmt.Sprintf("Request a GPU quota of %d.", need), customer),
		check("IAM-LEAST", "Installer role has no wildcard permissions", len(wild) == 0,
			"No wildcard actions on the installer role.", "Wildcard actions on the installer role: "+strings.Join(wild, ", ")+".",
			"Replace wildcards with the named actions the modules use.", ourConfig),
		check("KMS", "Customer holds the encryption key", a.Encryption == "customer-managed",
			"Volumes and buckets use the customer's own key.", "Encryption key is \""+a.Encryption+"\".",
			"Use a customer-managed key for volumes, buckets and secrets.", ourConfig),
		check("EXPOSE", "Models are not reachable from the internet", !a.PublicEndpoint,
			"Inference is reachable only inside the VPC.", "The inference endpoint is public.",
			"Use an internal load balancer.", ourConfig),
		check("MTLS", "Service mesh requires mutual TLS", a.MeshMTLS == "STRICT",
			"Mesh mTLS is STRICT.", "Mesh mTLS is \""+a.MeshMTLS+"\", so plain text is accepted.",
			"Set PeerAuthentication to STRICT.", ourConfig),
	}
}

func Failed(c []Check) []Check {
	out := []Check{}
	for _, x := range c {
		if !x.Pass {
			out = append(out, x)
		}
	}
	return out
}

// Remediate returns the account as it would be with every fix made; the caller checks it again.
func Remediate(a Account) Account {
	for _, c := range Failed(Policy(a)) {
		switch c.Code {
		case "NET-AZ":
			for _, z := range []string{a.Region + "a", a.Region + "b"} {
				if !slices.Contains(a.PrivateSubnetAZs, z) {
					a.PrivateSubnetAZs = append(slices.Clone(a.PrivateSubnetAZs), z)
				}
			}
		case "NET-EGRESS":
			a.VPCEndpoints = append(slices.Clone(a.VPCEndpoints), missingEndpoints(a)...)
		case "GPU-QUOTA":
			a.GPUQuota = a.GPUsNeeded()
		case "IAM-LEAST":
			a.InstallerActions = []string{"eks:CreateCluster", "eks:CreateNodegroup", "ec2:CreateVpcEndpoint", "s3:CreateBucket", "kms:CreateGrant", "iam:PassRole"}
		case "KMS":
			a.Encryption = "customer-managed"
		case "EXPOSE":
			a.PublicEndpoint = false
		case "MTLS":
			a.MeshMTLS = "STRICT"
		}
	}
	return a
}

type Resource struct {
	ID    string   `json:"id"`
	Layer string   `json:"layer"`
	Tool  string   `json:"tool"`
	Spec  string   `json:"spec"`
	Needs []string `json:"needs,omitempty"`
}

var Layers = []string{"Compute", "ML components", "Integrations", "Model services"}

// Plan lists what will exist, in dependency order.
func Plan(a Account) []Resource {
	r := []Resource{
		{ID: "network", Layer: Layers[0], Tool: "Terraform", Spec: fmt.Sprintf("existing VPC, %d private zones, endpoints %s", distinct(a.PrivateSubnetAZs), strings.Join(a.VPCEndpoints, " "))},
		{ID: "cluster", Layer: Layers[0], Tool: "Terraform", Spec: "EKS, private API, secrets encrypted with the " + a.Encryption + " key", Needs: []string{"network"}},
		{ID: "gpu-pool", Layer: Layers[0], Tool: "Terraform", Spec: fmt.Sprintf("GPU node pool, %d GPUs", a.GPUsNeeded()), Needs: []string{"cluster"}},
		{ID: "mesh", Layer: Layers[1], Tool: "Helm", Spec: "Istio, PeerAuthentication " + a.MeshMTLS, Needs: []string{"cluster"}},
		{ID: "serving", Layer: Layers[1], Tool: "Helm", Spec: "KServe controller with vLLM runtime", Needs: []string{"gpu-pool", "mesh"}},
		{ID: "metrics", Layer: Layers[1], Tool: "Helm", Spec: "Prometheus and Grafana, kept inside the VPC", Needs: []string{"cluster"}},
		{ID: "model-store", Layer: Layers[2], Tool: "Terraform", Spec: "S3 bucket for weights, " + a.Encryption + " key, no public access", Needs: []string{"network"}},
		{ID: "sso", Layer: Layers[2], Tool: "Helm", Spec: "gateway signs users in with the customer's identity provider", Needs: []string{"mesh"}},
	}
	for _, m := range a.Models {
		r = append(r, Resource{ID: "model-" + m.Name, Layer: Layers[3], Tool: "InferenceService",
			Spec: fmt.Sprintf("replicas: %d, GPUs each: %d", m.Replicas, m.GPUs), Needs: []string{"serving", "model-store", "sso"}})
	}
	return r
}

// Hash binds an approval to exactly the account and plan that were reviewed.
func Hash(a Account) string {
	b, _ := json.Marshal(a)
	s := sha256.Sum256(b)
	return hex.EncodeToString(s[:6])
}
