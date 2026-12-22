package gate

import (
	"encoding/json"
	"fmt"
	"regexp"
	"slices"
	"sort"
	"strings"
)

const account = "arn:aws:iam::111111111111"

type statement struct {
	Effect    string
	Action    any
	NotAction any
	Resource  any
	Principal any
	Condition map[string]map[string]any
}

type jewel struct {
	name, cloud string
	actions     []string
	targets     []string
}

type identity struct {
	id, name, cloud, arn string
	entry                bool
	allow, deny          []statement
	trust                []statement
	gcpRoles             []string
}

type edge struct{ to, how string }

type model struct {
	ids    map[string]*identity
	jewels []jewel
	edges  map[string][]edge
	direct map[string]map[string]string
}

// Path is one way from an entry point to one crown jewel.
type Path struct {
	EntryID string   `json:"entry_id"`
	Entry   string   `json:"entry"`
	Jewel   string   `json:"jewel"`
	Steps   []string `json:"steps"`
}

// Unknown is something the gate cannot evaluate; it blocks rather than passes.
type Unknown struct {
	Address string `json:"address"`
	Why     string `json:"why"`
}

func list(v any) []string {
	switch x := v.(type) {
	case string:
		return []string{x}
	case []any:
		var out []string
		for _, e := range x {
			if s, ok := e.(string); ok {
				out = append(out, s)
			}
		}
		return out
	}
	return nil
}

func statements(doc string) ([]statement, error) {
	var d struct{ Statement json.RawMessage }
	if err := json.Unmarshal([]byte(doc), &d); err != nil {
		return nil, err
	}
	var many []statement
	if err := json.Unmarshal(d.Statement, &many); err == nil {
		return many, nil
	}
	var one statement
	if err := json.Unmarshal(d.Statement, &one); err != nil {
		return nil, err
	}
	return []statement{one}, nil
}

func glob(pattern, s string) bool {
	re := "^" + strings.NewReplacer(`\*`, ".*", `\?`, ".").Replace(regexp.QuoteMeta(pattern)) + "$"
	ok, _ := regexp.MatchString(re, s)
	return ok
}

func covers(sts []statement, action, target string) bool {
	for _, s := range sts {
		for _, a := range list(s.Action) {
			if !glob(strings.ToLower(a), strings.ToLower(action)) {
				continue
			}
			for _, r := range list(s.Resource) {
				if glob(r, target) {
					return true
				}
			}
		}
	}
	return false
}

func tag(r Resource, field, key string) string {
	m, _ := r.Values[field].(map[string]any)
	return str(m, key)
}

func saEmail(s string) string {
	s = strings.TrimPrefix(s, "serviceAccount:")
	if i := strings.LastIndex(s, "/"); i >= 0 {
		s = s[i+1:]
	}
	return s
}

func build(res []Resource) (*model, []Unknown) {
	m := &model{ids: map[string]*identity{}, edges: map[string][]edge{}, direct: map[string]map[string]string{}}
	var unknown []Unknown
	roles := map[string]*identity{}
	gcpOf := map[string]string{}
	gcp := func(email string) *identity {
		id := "gcp:" + email
		if m.ids[id] == nil {
			m.ids[id] = &identity{id: id, name: "GCP service account " + strings.Split(email, "@")[0], cloud: "gcp"}
		}
		return m.ids[id]
	}
	parse := func(r Resource, field string) []statement {
		doc := str(r.Values, field)
		if doc == "" || r.unknown[field] == true {
			unknown = append(unknown, Unknown{r.Address, field + " is only known after apply, so it cannot be checked"})
			return nil
		}
		sts, err := statements(doc)
		if err != nil {
			unknown = append(unknown, Unknown{r.Address, field + " is not a readable policy document"})
			return nil
		}
		for _, s := range sts {
			if s.NotAction != nil {
				unknown = append(unknown, Unknown{r.Address, "NotAction is not evaluated by this gate"})
			}
		}
		return sts
	}

	for _, r := range res {
		switch r.Type {
		case "aws_iam_role":
			name := str(r.Values, "name")
			label := tag(r, "tags", "workload")
			if label == "" {
				label = "AWS role " + name
			}
			id := &identity{id: "aws:" + name, name: label, cloud: "aws", arn: account + ":role/" + name, trust: parse(r, "assume_role_policy")}
			for _, s := range id.trust {
				p, _ := s.Principal.(map[string]any)
				if s.Effect == "Allow" && (s.Principal == "*" || p["Federated"] != nil || p["Service"] != nil) {
					id.entry = true
				}
			}
			m.ids[id.id], roles[name] = id, id
			gcpOf[id.id] = tag(r, "tags", "gcp_identity")
		case "aws_secretsmanager_secret":
			if tag(r, "tags", "crown_jewel") == "true" {
				n := str(r.Values, "name")
				m.jewels = append(m.jewels, jewel{"secret " + n, "aws", []string{"secretsmanager:GetSecretValue"},
					[]string{"arn:aws:secretsmanager:us-east-1:111111111111:secret:" + n + "-a1b2c3"}})
			}
		case "aws_s3_bucket":
			if tag(r, "tags", "crown_jewel") == "true" {
				n := str(r.Values, "bucket")
				m.jewels = append(m.jewels, jewel{"bucket " + n, "aws", []string{"s3:GetObject", "s3:PutObject"},
					[]string{"arn:aws:s3:::" + n + "/terraform.tfstate"}})
			}
		case "aws_kms_alias":
			n := str(r.Values, "name")
			m.jewels = append(m.jewels, jewel{"signing key " + n, "aws", []string{"kms:Sign", "kms:PutKeyPolicy"},
				[]string{"arn:aws:kms:us-east-1:111111111111:" + n}})
		case "google_secret_manager_secret":
			if tag(r, "labels", "crown_jewel") == "true" {
				n := str(r.Values, "secret_id")
				m.jewels = append(m.jewels, jewel{"GCP secret " + n, "gcp", nil, []string{n}})
			}
		case "google_service_account":
			gcp(str(r.Values, "account_id") + "@acme-feed.iam.gserviceaccount.com").entry = true
		}
	}

	for _, r := range res {
		switch r.Type {
		case "aws_iam_role_policy":
			id := roles[str(r.Values, "role")]
			if id == nil {
				unknown = append(unknown, Unknown{r.Address, "the role this policy attaches to is not in the plan"})
				continue
			}
			for _, s := range parse(r, "policy") {
				if s.Effect == "Deny" {
					id.deny = append(id.deny, s)
				} else {
					id.allow = append(id.allow, s)
				}
			}
		case "aws_iam_role_policy_attachment":
			id := roles[str(r.Values, "role")]
			if id != nil && strings.HasSuffix(str(r.Values, "policy_arn"), ":policy/AdministratorAccess") {
				id.allow = append(id.allow, statement{Effect: "Allow", Action: "*", Resource: "*"})
			} else {
				unknown = append(unknown, Unknown{r.Address, "attached managed policy contents are not in the plan"})
			}
		case "google_project_iam_member":
			id := gcp(saEmail(str(r.Values, "member")))
			id.gcpRoles = append(id.gcpRoles, str(r.Values, "role"))
		case "google_secret_manager_secret_iam_member":
			id := gcp(saEmail(str(r.Values, "member")))
			if m.direct[id.id] == nil {
				m.direct[id.id] = map[string]string{}
			}
			m.direct[id.id]["GCP secret "+str(r.Values, "secret_id")] = str(r.Values, "role") + " on that secret"
		case "google_service_account_iam_member":
			role, member := str(r.Values, "role"), str(r.Values, "member")
			target := gcp(saEmail(str(r.Values, "service_account_id")))
			if strings.Contains(member, ".svc.id.goog[") {
				target.name = "Kubernetes workload " + member[strings.Index(member, "[")+1:len(member)-1]
			} else if role == "roles/iam.serviceAccountTokenCreator" || role == "roles/iam.serviceAccountUser" {
				from := gcp(saEmail(member))
				m.edges[from.id] = append(m.edges[from.id], edge{target.id, "holds " + role + " on it"})
			}
		}
	}
	m.link(gcpOf)
	return m, unknown
}

func pinnedSub(s statement) bool {
	for op, conds := range s.Condition {
		if !strings.HasPrefix(op, "String") {
			continue
		}
		for k, v := range conds {
			if strings.HasSuffix(k, ":sub") && !slices.ContainsFunc(list(v), func(x string) bool { return strings.Contains(x, "*") }) {
				return true
			}
		}
	}
	return false
}

func (m *model) link(gcpOf map[string]string) {
	ids := m.sorted()
	for _, a := range ids {
		for _, b := range ids {
			switch {
			case a == b:
			case a.cloud == "aws" && b.cloud == "aws":
				if covers(a.allow, "sts:AssumeRole", b.arn) && trusts(b, a.arn) {
					m.edges[a.id] = append(m.edges[a.id], edge{b.id, "may call sts:AssumeRole on it"})
				}
			case a.cloud == "gcp" && b.cloud == "aws":
				if a.id == "gcp:"+gcpOf[b.id] {
					m.edges[a.id] = append(m.edges[a.id], edge{b.id, "its trust policy accepts this Google identity"})
				}
			}
		}
		for _, role := range a.gcpRoles {
			if role == "roles/owner" || role == "roles/editor" || role == "roles/iam.serviceAccountTokenCreator" || role == "roles/iam.serviceAccountKeyAdmin" {
				for _, b := range ids {
					if b.cloud == "gcp" && b != a {
						m.edges[a.id] = append(m.edges[a.id], edge{b.id, role + " on the project lets it act as this account"})
					}
				}
			}
		}
	}
	for _, b := range ids {
		for _, s := range b.trust {
			p, _ := s.Principal.(map[string]any)
			if s.Effect == "Allow" && slices.Contains(list(p["Federated"]), "accounts.google.com") && !pinnedSub(s) {
				anon := &identity{id: "any-google", name: "Any Google account on the internet", cloud: "gcp", entry: true}
				m.ids[anon.id] = anon
				m.edges[anon.id] = append(m.edges[anon.id], edge{b.id, "trust policy has no :sub condition"})
			}
		}
	}
}

func trusts(role *identity, caller string) bool {
	for _, s := range role.trust {
		p, _ := s.Principal.(map[string]any)
		for _, who := range list(p["AWS"]) {
			if s.Effect == "Allow" && (who == caller || who == account+":root" || who == "*") {
				return true
			}
		}
	}
	return false
}

func (m *model) sorted() []*identity {
	var out []*identity
	for _, id := range m.ids {
		out = append(out, id)
	}
	sort.Slice(out, func(i, j int) bool { return out[i].id < out[j].id })
	return out
}

func (m *model) holds(id *identity, j jewel) string {
	if id.cloud == "gcp" {
		if j.cloud != "gcp" {
			return ""
		}
		for _, r := range id.gcpRoles {
			if r == "roles/owner" || r == "roles/secretmanager.secretAccessor" || r == "roles/secretmanager.admin" {
				return r + " on the project"
			}
		}
		return m.direct[id.id][j.name]
	}
	if j.cloud != "aws" {
		return ""
	}
	for _, a := range []string{"iam:PutRolePolicy", "iam:AttachRolePolicy", "iam:UpdateAssumeRolePolicy"} {
		if covers(id.allow, a, id.arn) && !covers(id.deny, a, id.arn) {
			return a + " on itself, so it can grant itself this"
		}
	}
	for _, a := range j.actions {
		for _, t := range j.targets {
			if covers(id.allow, a, t) && !covers(id.deny, a, t) {
				return a
			}
		}
	}
	return ""
}

// paths is a breadth-first walk from every entry point, keeping the shortest way to each jewel.
func (m *model) paths() []Path {
	var out []Path
	for _, start := range m.sorted() {
		if !start.entry {
			continue
		}
		type node struct {
			id    string
			steps []string
		}
		seen, found := map[string]bool{start.id: true}, map[string]bool{}
		queue := []node{{start.id, []string{start.name}}}
		for len(queue) > 0 {
			n := queue[0]
			queue = queue[1:]
			for _, j := range m.jewels {
				if how := m.holds(m.ids[n.id], j); how != "" && !found[j.name] {
					found[j.name] = true
					steps := append(slices.Clone(n.steps), fmt.Sprintf("%s: %s", how, j.name))
					out = append(out, Path{start.id, start.name, j.name, steps})
				}
			}
			for _, e := range m.edges[n.id] {
				if !seen[e.to] {
					seen[e.to] = true
					queue = append(queue, node{e.to, append(slices.Clone(n.steps), fmt.Sprintf("%s (%s)", m.ids[e.to].name, e.how))})
				}
			}
		}
	}
	return out
}

func (m *model) entries() []Entry {
	var out []Entry
	for _, id := range m.sorted() {
		if id.entry {
			out = append(out, Entry{ID: id.id, Name: id.name})
		}
	}
	return out
}
