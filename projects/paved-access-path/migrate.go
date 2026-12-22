package main

import (
	"fmt"
	"strings"
)

type Service struct {
	Name     string   `json:"name"`
	Team     string   `json:"team"`
	Holds    string   `json:"holds"`
	Target   string   `json:"target"`
	Classes  []string `json:"classes"`
	Callers  []Caller `json:"callers"`
	Stage    string   `json:"stage"`
	Snippet  string   `json:"terraform,omitempty"`
	resource string
}

// Caller is a workload still presenting the old credential.
type Caller struct {
	Name  string `json:"name"`
	Moved bool   `json:"moved"`
}

func seedServices() []*Service {
	s := func(name, team, holds, target, resource string, classes []string, callers ...string) *Service {
		out := &Service{Name: name, Team: team, Holds: holds, Target: target, resource: resource, Classes: classes, Stage: "long-lived"}
		for _, c := range callers {
			out.Callers = append(out.Callers, Caller{Name: c})
		}
		return out
	}
	return []*Service{
		s("order-api", "checkout", "database password, 410 days old", "Vault dynamic database secret", "database",
			[]string{"leaked static password", "shared account"}, "order-api pods", "nightly-refunds cron"),
		s("menu-sync", "merchant", "AWS access key in CI variables", "AWS IAM role through OIDC", "aws",
			[]string{"leaked cloud key", "key in CI logs"}, "menu-sync pipeline"),
		s("courier-router", "dispatch", "kubeconfig with cluster admin", "SPIFFE workload identity", "spiffe",
			[]string{"standing admin access", "shared account"}, "courier-router pods", "on-call laptop script", "capacity report job"),
	}
}

func terraform(s *Service) string {
	slug := strings.ReplaceAll(s.Name, "-", "_")
	switch s.resource {
	case "database":
		return fmt.Sprintf(`resource "vault_database_secret_backend_role" "%s" {
  backend     = "database"
  name        = "%s"
  db_name     = "orders"
  default_ttl = 3600
  max_ttl     = 14400
  creation_statements = [
    "CREATE ROLE \"{{name}}\" LOGIN PASSWORD '{{password}}' VALID UNTIL '{{expiration}}' IN ROLE %s_app;",
  ]
}`, slug, s.Name, slug)
	case "aws":
		return fmt.Sprintf(`resource "aws_iam_role" "%s" {
  name                 = "%s-ci"
  max_session_duration = 3600
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRoleWithWebIdentity"
      Principal = { Federated = var.ci_oidc_provider_arn }
      Condition = { StringEquals = {
        "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
        "token.actions.githubusercontent.com:sub" = "repo:example/%s:ref:refs/heads/main"
      } }
    }]
  })
}`, slug, s.Name, s.Name)
	}
	return fmt.Sprintf(`resource "vault_pki_secret_backend_role" "%s" {
  backend          = "pki_workload"
  name             = "%s"
  allowed_uri_sans = ["spiffe://demo.internal/svc/%s"]
  allow_any_name   = false
  require_cn       = false
  max_ttl          = 3600
}`, slug, s.Name, s.Name)
}

func (b *Broker) service(name string) *Service {
	for _, s := range b.services {
		if s.Name == name {
			return s
		}
	}
	return nil
}

// Step advances one service: add the new path, move callers one at a time, then revoke the old secret.
func (b *Broker) Step(name, action string) error {
	b.mu.Lock()
	defer b.mu.Unlock()
	s := b.service(name)
	if s == nil {
		return errUnknown
	}
	deny := func(rule, fix string) error {
		b.record(s.Team, "migration refused", s.Name+": "+rule, false)
		return &Denial{rule, fix}
	}
	switch action {
	case "add":
		if s.Stage != "long-lived" {
			return deny("The new path is already there", "Move the callers")
		}
		s.Stage, s.Snippet = "both work", terraform(s)
		b.record(s.Team, "new path added", s.Name+": "+s.Target, true)
	case "move":
		if s.Stage != "both work" {
			return deny("There is no new path to move callers to", "Press Add new path first")
		}
		for i := range s.Callers {
			if !s.Callers[i].Moved {
				s.Callers[i].Moved = true
				b.record(s.Team, "caller moved", s.Callers[i].Name, true)
				return nil
			}
		}
		return deny("Every caller has moved", "Press Revoke old secret")
	case "revoke":
		if s.Stage != "both work" {
			return deny("The old secret can only be revoked once, after the new path exists", "Follow the order: add, move, revoke")
		}
		var left []string
		for _, c := range s.Callers {
			if !c.Moved {
				left = append(left, c.Name)
			}
		}
		if len(left) > 0 {
			return deny("Revoking now would cause an outage: still using the old secret: "+strings.Join(left, ", "), "Move them first")
		}
		s.Stage = "old secret revoked"
		b.record(s.Team, "old secret revoked", s.Name, true)
	default:
		return errUnknown
	}
	return nil
}

type Class struct {
	Name       string `json:"name"`
	Open       int    `json:"open"`
	Eliminated bool   `json:"eliminated"`
}

// A class counts as eliminated only when no service at all still carries it.
func classes(services []*Service) []Class {
	var out []Class
	at := map[string]int{}
	for _, s := range services {
		for _, c := range s.Classes {
			i, ok := at[c]
			if !ok {
				i = len(out)
				at[c] = i
				out = append(out, Class{Name: c})
			}
			if s.Stage != "old secret revoked" {
				out[i].Open++
			}
		}
	}
	for i := range out {
		out[i].Eliminated = out[i].Open == 0
	}
	return out
}
