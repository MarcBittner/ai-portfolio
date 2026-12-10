package policy

import (
	"strings"

	"github.com/hashicorp/hcl/v2"
	"github.com/hashicorp/hcl/v2/hclsyntax"
	"github.com/zclconf/go-cty/cty"
	"github.com/zclconf/go-cty/cty/function"
	"github.com/zclconf/go-cty/cty/function/stdlib"
)

var evalCtx = &hcl.EvalContext{Functions: map[string]function.Function{"jsonencode": stdlib.JSONEncodeFunc}}

func attr(body *hclsyntax.Body, name string) (string, int, bool) {
	a, ok := body.Attributes[name]
	if !ok {
		return "", 0, false
	}
	v, diags := a.Expr.Value(evalCtx)
	if diags.HasErrors() || !v.IsWhollyKnown() || v.IsNull() || v.Type() != cty.String {
		return "", a.SrcRange.Start.Line, true
	}
	return v.AsString(), a.SrcRange.Start.Line, true
}

func lintTerraform(c *collector, src string) {
	f, diags := hclsyntax.ParseConfig([]byte(src), c.file, hcl.InitialPos)
	if diags.HasErrors() {
		c.add("PARSE", High, c.file, 1, "Fix the HCL syntax.", "Terraform does not parse: %s", diags[0].Summary)
		return
	}
	for _, b := range f.Body.(*hclsyntax.Body).Blocks {
		if b.Type != "resource" || len(b.Labels) != 2 {
			continue
		}
		kind, res, line := b.Labels[0], b.Labels[0]+"."+b.Labels[1], b.TypeRange.Start.Line
		c.resources = append(c.resources, res)
		lintStanding(c, kind, res, line, b.Body)
		switch {
		case strings.HasPrefix(kind, "aws_iam_"):
			for _, name := range []string{"policy", "assume_role_policy"} {
				if doc, l, ok := attr(b.Body, name); ok {
					lintIAMDocument(c, doc, res, l)
				}
			}
			if arn, l, ok := attr(b.Body, "policy_arn"); ok && strings.HasSuffix(arn, "/AdministratorAccess") {
				c.add("IAM001", Critical, res, l, "Attach a policy scoped to what the workload calls.", "attaches AdministratorAccess")
			}
		case strings.HasPrefix(kind, "google_") && strings.Contains(kind, "_iam_"):
			if role, l, ok := attr(b.Body, "role"); ok && (role == "roles/owner" || role == "roles/editor") {
				c.add("GCP001", Critical, res, l, "Use a predefined role for the one service.", "%s is a basic role with project-wide write access", role)
			}
			if a, ok := b.Body.Attributes["member"]; ok {
				lintMember(c, b.Body, "member", res, a.SrcRange.Start.Line)
			}
			if a, ok := b.Body.Attributes["members"]; ok {
				src := a.Expr.Range()
				if v, d := a.Expr.Value(evalCtx); !d.HasErrors() && v.CanIterateElements() {
					for it := v.ElementIterator(); it.Next(); {
						if _, m := it.Element(); m.Type() == cty.String && public(m.AsString()) {
							c.add("GCP002", Critical, res, src.Start.Line, "Grant a named group or service account.", "%s makes this public", m.AsString())
						}
					}
				}
			}
		case kind == "google_service_account_key":
			c.add("GCP003", High, res, line, "Use workload identity federation.", "creates a long-lived service account key")
		case kind == "azurerm_role_assignment":
			role, _, _ := attr(b.Body, "role_definition_name")
			scope, l, _ := attr(b.Body, "scope")
			if (role == "Owner" || role == "Contributor" || role == "User Access Administrator") && broadScope(scope) {
				c.add("AZ001", Critical, res, l, "Assign a narrower role at resource-group or resource scope.", "%s at %s scope", role, scopeName(scope))
			}
		}
	}
}

func public(m string) bool { return m == "allUsers" || m == "allAuthenticatedUsers" }

func lintMember(c *collector, body *hclsyntax.Body, name, res string, line int) {
	if m, _, _ := attr(body, name); public(m) {
		c.add("GCP002", Critical, res, line, "Grant a named group or service account.", "%s makes this public", m)
	}
}

func broadScope(s string) bool {
	return !strings.Contains(s, "/resourceGroups/")
}

func scopeName(s string) string {
	if strings.HasPrefix(s, "/providers/Microsoft.Management/") {
		return "management-group"
	}
	return "subscription"
}
