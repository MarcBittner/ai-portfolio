package core

import (
	"fmt"
	"net/netip"
	"regexp"
	"strconv"
	"strings"
)

const Requester = "acme"

// ApplyDSL parses one change line and returns a modified copy of the intent. Grammar:
//
//	ALLOW <sg> <proto> <port> FROM <cidr> | REVOKE <sg> <proto> <port> FROM <cidr>
//	PEER <vpc> <vpc> | ADVERTISE <bgp-id> <cidr> | NONE
func ApplyDSL(line string, desired State) (State, error) {
	f := strings.Fields(strings.Trim(strings.TrimSpace(line), "`.\"'"))
	if len(f) == 0 {
		return nil, fmt.Errorf("empty change")
	}
	next := desired.Clone()
	switch strings.ToUpper(f[0]) {
	case "NONE":
		return nil, fmt.Errorf("the request does not map to a supported change")
	case "ALLOW", "REVOKE":
		if len(f) != 6 || strings.ToUpper(f[4]) != "FROM" {
			return nil, fmt.Errorf("expected: %s <sg> <proto> <port> FROM <cidr>", strings.ToUpper(f[0]))
		}
		sg, proto, cidr := f[1], strings.ToLower(f[2]), f[5]
		port, err := strconv.Atoi(f[3])
		if err != nil || port < 0 || port > 65535 {
			return nil, fmt.Errorf("bad port %q", f[3])
		}
		if _, err := netip.ParsePrefix(cidr); err != nil {
			return nil, fmt.Errorf("bad CIDR %q", cidr)
		}
		vpc := ""
		for _, r := range desired.ofKind("rule") {
			if r.Attrs["sg"] == sg {
				vpc = r.Attrs["vpc"]
			}
		}
		if vpc == "" {
			return nil, fmt.Errorf("unknown security group %q", sg)
		}
		id := fmt.Sprintf("%s:%s:%d:%s", sg, proto, port, cidr)
		if strings.ToUpper(f[0]) == "REVOKE" {
			if _, ok := next["rule/"+id]; !ok {
				return nil, fmt.Errorf("no such rule %s", id)
			}
			delete(next, "rule/"+id)
			return next, nil
		}
		next.Put(Res{"rule", id, map[string]string{"vpc": vpc, "sg": sg, "proto": proto, "port": strconv.Itoa(port), "source": cidr}})
	case "PEER":
		if len(f) != 3 || f[1] == f[2] {
			return nil, fmt.Errorf("expected: PEER <vpc> <vpc>")
		}
		a, b := desired["vpc/"+f[1]], desired["vpc/"+f[2]]
		if a.ID == "" || b.ID == "" {
			return nil, fmt.Errorf("unknown vpc in %q", line)
		}
		id := "peer-" + strings.TrimPrefix(f[1], "vpc-") + "-" + strings.TrimPrefix(f[2], "vpc-")
		next.Put(Res{"peering", id, map[string]string{"a": f[1], "b": f[2], "approved": Requester}})
	case "ADVERTISE":
		if len(f) != 3 {
			return nil, fmt.Errorf("expected: ADVERTISE <bgp-id> <cidr>")
		}
		g, ok := next["bgp/"+f[1]]
		if !ok {
			return nil, fmt.Errorf("unknown bgp session %q", f[1])
		}
		if _, err := netip.ParsePrefix(f[2]); err != nil {
			return nil, fmt.Errorf("bad CIDR %q", f[2])
		}
		g.Attrs["prefixes"] = strings.Join(append(splitList(g.Attrs["prefixes"]), f[2]), ",")
		next.Put(g)
	default:
		return nil, fmt.Errorf("unknown verb %q", f[0])
	}
	return next, nil
}

type Verdict struct {
	OK         bool        `json:"ok"`
	Violations []Violation `json:"violations"`
	Error      string      `json:"error,omitempty"`
}

// Judge applies a change and reports only the violations the change introduced.
func Judge(line string, desired State) (State, Verdict) {
	next, err := ApplyDSL(line, desired)
	if err != nil {
		return nil, Verdict{Error: err.Error()}
	}
	before := map[string]bool{}
	for _, v := range Check(desired) {
		before[v.Code+v.Key] = true
	}
	var introduced []Violation
	for _, v := range Check(next) {
		if !before[v.Code+v.Key] {
			introduced = append(introduced, v)
		}
	}
	return next, Verdict{OK: len(introduced) == 0, Violations: introduced}
}

var (
	cidrRe = regexp.MustCompile(`\b\d{1,3}(?:\.\d{1,3}){3}/\d{1,2}\b`)
	portRe = regexp.MustCompile(`\bport (\d{1,5})\b|\b(\d{2,5})\b`)
	words  = []struct {
		w string
		p int
	}{{"ssh", 22}, {"rdp", 3389}, {"postgres", 5432}, {"mysql", 3306}, {"redis", 6379}, {"mongo", 27017}, {"https", 443}, {"http", 80}}
)

// ParseRules is the offline natural-language reader: keywords only, no model.
func ParseRules(text string, desired State) (string, error) {
	t := strings.ToLower(text)
	cidr := cidrRe.FindString(t)
	has := func(ws ...string) bool {
		for _, w := range ws {
			if strings.Contains(t, w) {
				return true
			}
		}
		return false
	}
	switch {
	case has("peer"):
		var found []string
		for _, r := range desired.ofKind("vpc") {
			if mentions(t, r) {
				found = append(found, r.ID)
			}
		}
		if len(found) == 1 {
			found = append([]string{"vpc-acme-prod"}, found...)
		}
		if len(found) != 2 {
			return "NONE", fmt.Errorf("could not tell which two VPCs to peer")
		}
		return "PEER " + found[0] + " " + found[1], nil
	case has("advertise", "announce"):
		if cidr == "" {
			return "NONE", fmt.Errorf("no prefix found")
		}
		id := "bgp-edge-1"
		if has("edge-2", "second") {
			id = "bgp-edge-2"
		}
		return "ADVERTISE " + id + " " + cidr, nil
	case has("open", "allow", "let ", "permit", "expose", "close", "revoke", "remove"):
		port, name := 0, ""
		for _, w := range words {
			if strings.Contains(t, w.w) {
				port = w.p
				break
			}
		}
		if m := portRe.FindStringSubmatch(t); port == 0 && m != nil {
			port, _ = strconv.Atoi(m[1] + m[2])
		}
		switch {
		case has("bastion", "ssh"):
			name = "bastion-sg"
		case has("db", "database", "postgres", "mysql"):
			name = "db-sg"
		case has("web"):
			name = "web-sg"
		}
		if cidr == "" && has("everyone", "anyone", "world", "internet", "public", "anywhere") {
			cidr = "0.0.0.0/0"
		}
		if port == 0 || name == "" || cidr == "" {
			return "NONE", fmt.Errorf("need a service, a group and a source")
		}
		verb := "ALLOW"
		if has("close", "revoke", "remove") {
			verb = "REVOKE"
		}
		return fmt.Sprintf("%s %s tcp %d FROM %s", verb, name, port, cidr), nil
	}
	return "NONE", fmt.Errorf("no supported change found")
}

func mentions(t string, v Res) bool {
	if strings.Contains(t, v.ID) {
		return true
	}
	for _, tok := range strings.Split(strings.TrimPrefix(v.ID, "vpc-"), "-") {
		if tok == v.Attrs["tenant"] && tok == Requester {
			continue
		}
		if regexp.MustCompile(`\b` + regexp.QuoteMeta(tok) + `\b`).MatchString(t) {
			return true
		}
	}
	return false
}
