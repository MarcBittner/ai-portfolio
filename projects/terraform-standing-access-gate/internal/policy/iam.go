package policy

import (
	"encoding/json"
	"strings"
)

type stringList []string

func (s *stringList) UnmarshalJSON(b []byte) error {
	var one string
	if json.Unmarshal(b, &one) == nil {
		*s = stringList{one}
		return nil
	}
	var many []string
	err := json.Unmarshal(b, &many)
	*s = many
	return err
}

type statement struct {
	Effect    string
	Action    stringList
	NotAction stringList
	Resource  stringList
	Principal any
	Condition map[string]map[string]any
}

// Actions that let a principal grant itself more than it was given.
var escalation = []string{"iam:passrole", "iam:createpolicyversion", "iam:setdefaultpolicyversion", "iam:attachrolepolicy",
	"iam:attachuserpolicy", "iam:putrolepolicy", "iam:putuserpolicy", "iam:updateassumerolepolicy", "iam:createaccesskey"}

func readOnly(action string) bool {
	_, op, _ := strings.Cut(action, ":")
	for _, p := range []string{"Get", "List", "Describe", "BatchGet", "Head"} {
		if strings.HasPrefix(op, p) {
			return true
		}
	}
	return false
}

func lintIAMDocument(c *collector, doc, res string, line int) {
	var p struct{ Statement []statement }
	if err := json.Unmarshal([]byte(doc), &p); err != nil || len(p.Statement) == 0 {
		c.add("PARSE", High, res, line, "Write the policy as a literal JSON document or jsonencode({...}).", "IAM policy document could not be read, so it cannot be approved")
		return
	}
	for _, s := range p.Statement {
		if s.Effect != "Allow" {
			continue
		}
		if len(s.NotAction) > 0 {
			c.add("IAM001", Critical, res, line, "List the actions you need.", "Allow with NotAction grants everything except the listed actions")
		}
		writes := false
		for _, a := range s.Action {
			switch {
			case a == "*":
				c.add("IAM001", Critical, res, line, "List the actions the workload calls.", `action "*" is full administrator access`)
			case strings.HasSuffix(a, ":*"):
				c.add("IAM001", High, res, line, "List the actions the workload calls.", "%s grants every action in the service", a)
			}
			if !readOnly(a) {
				writes = true
			}
		}
		anyResource := false
		for _, r := range s.Resource {
			anyResource = anyResource || r == "*"
		}
		if writes && anyResource {
			c.add("IAM002", High, res, line, "Name the bucket, queue or key ARN.", `write actions on Resource "*"`)
		}
		for _, a := range s.Action {
			for _, e := range escalation {
				if strings.ToLower(a) == e && anyResource {
					c.add("IAM003", Critical, res, line, "Scope to one role ARN and add iam:PassedToService.", "%s on any resource is a privilege escalation path", a)
				}
			}
		}
		if s.Principal != nil {
			lintTrust(c, s, res, line)
		}
	}
}

func lintTrust(c *collector, s statement, res string, line int) {
	b, _ := json.Marshal(s.Principal)
	if strings.Contains(string(b), `"*"`) && len(s.Condition) == 0 {
		c.add("IAM004", Critical, res, line, "Name the account or role that may assume this.", "trust policy lets any AWS principal assume the role")
		return
	}
	lintHumanTrust(c, s, string(b), res, line)
	if !strings.Contains(string(b), "oidc-provider/") {
		return
	}
	for _, kv := range s.Condition {
		for k, v := range kv {
			vb, _ := json.Marshal(v)
			if strings.HasSuffix(k, ":sub") && !strings.Contains(string(vb), "*") {
				return
			}
		}
	}
	c.add("IAM005", High, res, line, "Add a StringEquals condition on <issuer>:sub naming one namespace and service account.",
		"workload identity trust is not pinned to one service account")
}
