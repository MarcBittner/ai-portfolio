package control

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"strings"

	tfjson "github.com/hashicorp/terraform-json"
)

// call is one request that Terraform's AWS provider would make for a change in the plan.
type call struct {
	form  url.Values
	order int
}

// callsOf turns a plan into calls, in the order Terraform keeps: a key that is replaced is destroyed
// first, then its user is updated, then the new key is made. Users go last, after their keys.
func callsOf(raw []byte) ([]call, []string, error) {
	var plan tfjson.Plan
	if err := json.Unmarshal(raw, &plan); err != nil {
		return nil, nil, err
	}
	var out []call
	var skipped []string
	add := func(order int, kv ...string) {
		f := url.Values{}
		for i := 0; i < len(kv); i += 2 {
			f.Set(kv[i], kv[i+1])
		}
		out = append(out, call{f, order})
	}
	for _, r := range plan.ResourceChanges {
		a := r.Change.Actions
		if a.NoOp() || a.Read() {
			continue
		}
		before, _ := r.Change.Before.(map[string]any)
		after, _ := r.Change.After.(map[string]any)
		str := func(m map[string]any, k string) string { s, _ := m[k].(string); return s }
		sensor, _ := r.Index.(string)
		switch r.Type {
		case "aws_iam_access_key":
			if a.CreateBeforeDestroy() {
				return nil, nil, fmt.Errorf("%s: what AWS does here after the rename is not known, so the stand-in does not play it", r.Address)
			}
			if a.Delete() || a.Replace() {
				add(0, "Action", "DeleteAccessKey", "UserName", str(before, "user"), "AccessKeyId", str(before, "id"))
			}
			if a.Create() || a.Replace() {
				add(2, "Action", "CreateAccessKey", "UserName", str(after, "user"))
			}
		case "aws_iam_user":
			switch {
			case a.Create():
				add(1, "Action", "CreateUser", "UserName", str(after, "name"), "Sensor", sensor)
			case a.Update() && str(before, "name") != str(after, "name"):
				add(1, "Action", "UpdateUser", "UserName", str(before, "name"), "NewUserName", str(after, "name"))
			case a.Update():
				add(1, "Action", "TagUser", "UserName", str(before, "name"))
			case a.Delete():
				add(3, "Action", "DeleteUser", "UserName", str(before, "name"))
			}
		default:
			skipped = append(skipped, r.Address)
		}
	}
	ordered := make([]call, 0, len(out))
	for step := range 4 {
		for _, c := range out {
			if c.order == step {
				ordered = append(ordered, c)
			}
		}
	}
	return ordered, skipped, nil
}

// count sums up calls for the log: "41 DeleteAccessKey, 41 UpdateUser".
func count(calls []call) string {
	n := map[string]int{}
	var names []string
	for _, c := range calls {
		a := c.form.Get("Action")
		if n[a] == 0 {
			names = append(names, a)
		}
		n[a]++
	}
	parts := make([]string, len(names))
	for i, a := range names {
		parts[i] = fmt.Sprintf("%d %s", n[a], a)
	}
	return strings.Join(parts, ", ")
}

func (c *Control) iam(ctx context.Context, form url.Values) error {
	req, err := http.NewRequestWithContext(ctx, "POST", c.privateURL+"/iam", strings.NewReader(form.Encode()))
	if err != nil {
		return err
	}
	req.Header.Set("Content-Type", "application/x-www-form-urlencoded")
	res, err := c.local.Do(req)
	if err != nil {
		return err
	}
	defer res.Body.Close()
	b, _ := io.ReadAll(io.LimitReader(res.Body, 4096))
	if res.StatusCode != 200 {
		return fmt.Errorf("%s: %s", form.Get("Action"), strings.TrimSpace(string(b)))
	}
	return nil
}
