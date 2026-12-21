package mesh

import "strings"

type Plan struct {
	Matched   []string `json:"matched"`
	API       []string `json:"api_changes"`
	UI        []string `json:"ui_changes"`
	Tests     []string `json:"tests"`
	Questions []string `json:"questions_for_product_and_design"`
}

type rule struct {
	name      string
	words     []string
	api, ui   []string
	tests     []string
	questions []string
}

var rules = []rule{
	{"alerting", []string{"alert", "notify", "notification", "webhook", "page me", "email"},
		[]string{"POST /api/v1/subscriptions {event, url} with an Idempotency-Key", "Peer state changes publish peer.up / peer.down events, signed, retried with backoff"},
		[]string{"Notifications panel on the peer page with a test-delivery button"},
		[]string{"A down peer produces exactly one delivery per subscription", "A failed delivery is retried and then marked failed, not dropped"},
		[]string{"Who is paged, and is there a quiet period for flapping peers?"}},
	{"latency", []string{"latency", "slow", "fast", "millisecond", "lag", "performance"},
		[]string{"GET /api/v1/route accepts max_latency_ms and returns 409 when no path fits", "Link metrics get a 5-minute rolling p95"},
		[]string{"Latency budget field in the route tester, with the failing hop highlighted"},
		[]string{"A path over budget is refused with the offending hop named", "Budget at exactly the path latency passes"},
		[]string{"Is the budget per customer or per route?"}},
	{"access", []string{"invite", "access", "permission", "role", "admin", "customer", "tenant", "acl"},
		[]string{"POST /api/v1/invitations and GET /api/v1/members, scoped to the caller's tenant", "Every read and write is checked against the tenant on the token"},
		[]string{"Members page with role selector; read-only roles see no write buttons"},
		[]string{"A member of tenant A cannot read tenant B's peers (404, not 403)", "Revoking a role takes effect on the next request"},
		[]string{"Which roles exist on day one, and who can grant the first admin?"}},
	{"onboarding", []string{"onboard", "add", "join", "enroll", "setup", "install", "new site", "new peer"},
		[]string{"POST /api/v1/peers already exists: add an enrollment token that expires and can be used once", "GET /api/v1/peers/{id}/config returns the client config"},
		[]string{"Add-peer wizard: name, site, then a copyable install command"},
		[]string{"A replayed Idempotency-Key does not create a second peer", "An expired enrollment token is refused"},
		[]string{"Which operating systems does the wizard have to cover first?"}},
	{"outage", []string{"outage", "down", "offline", "partition", "failover", "reroute", "resilien"},
		[]string{"GET /api/v1/network summary adds partitions and the peers each partition holds", "Route responses explain why a path is missing"},
		[]string{"Partition banner above the topology that names the isolated peers"},
		[]string{"Taking down the only bridge peer reports two partitions", "Bringing it back reports one"},
		[]string{"Should customers see partitions, or only operators?"}},
}

// PlanFor turns a plain-language requirement into a checklist for API, UI and tests. It is keyword-driven so the same text always gives the same plan.
func PlanFor(text string) Plan {
	t := strings.ToLower(text)
	p := Plan{}
	for _, r := range rules {
		hit := false
		for _, w := range r.words {
			if strings.Contains(t, w) {
				hit = true
				break
			}
		}
		if !hit {
			continue
		}
		p.Matched = append(p.Matched, r.name)
		p.API = append(p.API, r.api...)
		p.UI = append(p.UI, r.ui...)
		p.Tests = append(p.Tests, r.tests...)
		p.Questions = append(p.Questions, r.questions...)
	}
	if len(p.Matched) == 0 {
		p.Questions = []string{"No known area matched. Who is the user, what do they see before and after, and which peer or link does it touch?"}
	}
	return p
}
