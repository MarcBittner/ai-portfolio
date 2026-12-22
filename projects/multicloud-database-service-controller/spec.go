package main

import (
	"fmt"
	"net/netip"
	"regexp"
	"slices"
	"strings"
)

var regions = map[string][]string{
	"aws":   {"us-east-1", "us-west-2", "eu-west-1"},
	"gcp":   {"us-central1", "europe-west1", "asia-southeast1"},
	"azure": {"eastus2", "westeurope", "southeastasia"},
}

func zones(cloud, region string) []string {
	suffixes := []string{"a", "b", "c"}
	switch {
	case cloud == "azure":
		suffixes = []string{"1", "2", "3"}
	case region == "europe-west1":
		suffixes = []string{"b", "c", "d"}
	}
	for i, s := range suffixes {
		if cloud == "aws" {
			suffixes[i] = region + s
		} else {
			suffixes[i] = region + "-" + s
		}
	}
	return suffixes
}

type size struct {
	CPU    int    `json:"cpu"`
	Memory int    `json:"memory_gb"`
	AWS    string `json:"aws"`
	GCP    string `json:"gcp"`
	Azure  string `json:"azure"`
}

var sizes = map[string]size{
	"small":  {2, 8, "m6i.large", "n2-standard-2", "Standard_D2s_v5"},
	"medium": {4, 16, "m6i.xlarge", "n2-standard-4", "Standard_D4s_v5"},
	"large":  {8, 32, "m6i.2xlarge", "n2-standard-8", "Standard_D8s_v5"},
}

func (s size) machine(cloud string) string {
	return map[string]string{"aws": s.AWS, "gcp": s.GCP, "azure": s.Azure}[cloud]
}

type Spec struct {
	Name                string   `json:"name"`
	Environment         string   `json:"environment"`
	Cloud               string   `json:"cloud"`
	Region              string   `json:"region"`
	Size                string   `json:"size"`
	Replicas            int      `json:"replicas"`
	StorageGB           int      `json:"storage_gb"`
	BackupRetentionDays int      `json:"backup_retention_days"`
	AllowedCIDRs        []string `json:"allowed_cidrs"`
}

type Violation struct {
	Field   string `json:"field"`
	Message string `json:"message"`
}

var namePattern = regexp.MustCompile(`^[a-z][a-z0-9-]{1,30}[a-z0-9]$`)

// Validate returns every rule the spec breaks, so a caller can fix them all in one round.
func Validate(s Spec) []Violation {
	var v []Violation
	add := func(f, format string, a ...any) { v = append(v, Violation{f, fmt.Sprintf(format, a...)}) }
	if !namePattern.MatchString(s.Name) {
		add("name", "use 3 to 32 lower-case letters, digits or hyphens, starting with a letter")
	}
	if s.Environment != "production" && s.Environment != "development" {
		add("environment", "must be production or development")
	}
	if r, ok := regions[s.Cloud]; !ok {
		add("cloud", "must be aws, gcp or azure")
	} else if !slices.Contains(r, s.Region) {
		add("region", "%s offers %s", s.Cloud, strings.Join(r, ", "))
	}
	if _, ok := sizes[s.Size]; !ok {
		add("size", "must be small, medium or large")
	}
	if s.Replicas < 1 || s.Replicas > 5 {
		add("replicas", "a service has 1 to 5 database nodes")
	}
	if s.StorageGB < 20 || s.StorageGB > 4000 {
		add("storage_gb", "must be between 20 and 4000")
	}
	if s.BackupRetentionDays < 1 || s.BackupRetentionDays > 35 {
		add("backup_retention_days", "must be between 1 and 35")
	}
	if len(s.AllowedCIDRs) == 0 {
		add("allowed_cidrs", "name at least one network that may connect")
	}
	for _, c := range s.AllowedCIDRs {
		p, err := netip.ParsePrefix(c)
		if err != nil {
			add("allowed_cidrs", "%q is not a network in CIDR form", c)
		} else if p.Bits() == 0 && s.Environment == "production" {
			add("allowed_cidrs", "%s opens a production database to the whole internet", c)
		}
	}
	if s.Environment == "production" {
		if s.Replicas < 3 {
			add("replicas", "production needs 3 nodes, so a failover still leaves a standby")
		}
		if s.BackupRetentionDays < 14 {
			add("backup_retention_days", "production keeps backups for at least 14 days")
		}
	}
	return v
}
