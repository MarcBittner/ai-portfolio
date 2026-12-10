package policy

import (
	"strings"

	"github.com/hashicorp/hcl/v2/hclsyntax"
	"github.com/zclconf/go-cty/cty"
)

const jitFix = "Replace it with a role the person assumes with MFA for a limited time (see the suggested just-in-time grant)."

// MaxSession is the longest role session that does not count as standing access, in seconds.
const MaxSession = 3600

// lintStanding flags access that stays on after the work is done.
func lintStanding(c *collector, kind, res string, line int, body *hclsyntax.Body) {
	switch kind {
	case "aws_iam_user_policy", "aws_iam_user_policy_attachment", "aws_iam_group_policy", "aws_iam_group_policy_attachment":
		c.add("STAND001", High, res, line, jitFix, "grants a person or group permission that never expires")
	case "aws_iam_access_key":
		c.add("STAND002", Critical, res, line, "Use short-lived credentials from a role session.", "creates a long-lived access key")
	case "aws_ssoadmin_account_assignment":
		c.add("STAND003", High, res, line, jitFix, "assigns a permission set to an account with no end date")
	}
	if arn, l, ok := attr(body, "policy_arn"); ok && (strings.HasSuffix(arn, "/PowerUserAccess") || strings.HasSuffix(arn, "/IAMFullAccess")) {
		c.add("STAND004", High, res, l, jitFix, "attaches the broad managed policy %s", arn[strings.LastIndex(arn, "/")+1:])
	}
	if a, ok := body.Attributes["max_session_duration"]; ok && kind == "aws_iam_role" {
		v, d := a.Expr.Value(evalCtx)
		if d.HasErrors() || !v.IsWhollyKnown() || v.IsNull() || v.Type() != cty.Number {
			c.add("STAND005", Medium, res, a.SrcRange.Start.Line, "Write the number of seconds.", "session length cannot be read")
		} else if n, _ := v.AsBigFloat().Int64(); n > MaxSession {
			c.add("STAND005", High, res, a.SrcRange.Start.Line, "Set max_session_duration to 3600 or less.", "role sessions last %d hours", n/3600)
		}
	}
}

// A person assuming a role without MFA is as good as holding it.
func lintHumanTrust(c *collector, s statement, principal, res string, line int) {
	if !strings.Contains(principal, ":user/") {
		return
	}
	for op, kv := range s.Condition {
		if v, ok := kv["aws:MultiFactorAuthPresent"]; ok && op == "Bool" && v == "true" {
			return
		}
	}
	c.add("STAND006", High, res, line, `Require Bool aws:MultiFactorAuthPresent = "true".`, "a person can assume this role without MFA")
}
