package main

import "strings"

type rc = string

func plan(changes ...rc) string {
	return "{\n  \"resource_changes\": [\n" + strings.Join(changes, ",\n") + "\n  ]\n}"
}

func res(address, typ, actions, before, after string) rc {
	return `    {"address": "` + address + `", "type": "` + typ + `",
     "change": {"actions": [` + actions + `],
                "before": ` + before + `,
                "after": ` + after + `}}`
}

// Seed fills the board with invented services and releases.
func (b *Board) Seed() {
	b.Services = []*Service{
		{"live-session-sync", "Keeps everyone in a shared drawing session seeing the same markups", 1, 99.9, 35.4, "Priya", true, true, true},
		{"markup-api", "Saves and returns markups, measurements and comments", 2, 99.9, 9.2, "Jonah", true, true, true},
		{"drawing-render", "Turns large drawing sheets into tiles for screen and phone", 2, 99.5, 61, "Mei", true, true, true},
		{"ai-drawing-review", "Model inference that flags clashes and missing details", 2, 99.0, 122, "Luis", false, true, true},
	}
	task := func(image string) rc {
		return res("aws_ecs_task_definition."+image, "aws_ecs_task_definition", `"create", "delete"`,
			`{"image": "`+image+`:41"}`, `{"image": "`+image+`:42"}`)
	}
	store := func(actions, address string) rc {
		return res(address, "aws_elasticache_replication_group", actions, `{"node_type": "cache.r6g.large"}`, `{"node_type": "cache.r7g.large"}`)
	}
	port := func(cidr string) rc {
		return res("aws_security_group_rule.sessions_redis", "aws_security_group_rule", `"create"`, "null",
			`{"type": "ingress", "from_port": 6379, "cidr_blocks": ["`+cidr+`"]}`)
	}
	gpu := res("aws_eks_node_group.review_gpu", "aws_eks_node_group", `"update"`,
		`{"instance_types": ["g5.2xlarge"], "scaling_config": [{"desired_size": 2}]}`,
		`{"instance_types": ["g5.2xlarge"], "scaling_config": [{"desired_size": 6}]}`)
	role := func(action string) rc {
		return res("aws_iam_role_policy.review_models", "aws_iam_role_policy", `"update"`, "{}",
			`{"policy": "{\"Statement\":[{\"Effect\":\"Allow\",\"Action\":\"`+action+`\",\"Resource\":\"arn:aws:s3:::review-models/*\"}]}"}`)
	}
	b.Releases = []*Release{
		{ID: "REL-201", Service: "markup-api", Title: "Export all markups on a sheet set", By: "Jonah", LeadHours: 6, Status: "waiting",
			Plan: plan(task("markup-api")), rates: []float64{0.03, 0.03, 0.04, 0.03}},
		{ID: "REL-202", Service: "live-session-sync", Title: "Move session state to a newer cache", By: "Priya", LeadHours: 30, Status: "waiting",
			Plan:      plan(store(`"delete", "create"`, "aws_elasticache_replication_group.sessions"), port("0.0.0.0/0")),
			Corrected: plan(store(`"create"`, "aws_elasticache_replication_group.sessions_v2"), port("10.20.0.0/16")),
			rates:     []float64{0.04, 0.05, 0.05, 0.04}},
		{ID: "REL-203", Service: "drawing-render", Title: "New tile renderer for large sheets", By: "Mei", LeadHours: 18, Status: "waiting",
			Plan:  plan(task("drawing-render"), res("kubernetes_deployment.render", "kubernetes_deployment", `"update"`, `{"replicas": 4}`, `{"replicas": 1}`)),
			rates: []float64{0.4, 11.8, 12, 12}},
		{ID: "REL-204", Service: "ai-drawing-review", Title: "Larger review model", By: "Luis", LeadHours: 52, Status: "waiting",
			Plan:      plan(gpu, role("s3:*")),
			Corrected: plan(gpu, role("s3:GetObject")),
			rates:     []float64{0.2, 0.3, 0.3, 0.2}},
	}
	b.Incidents = nil
	b.history = nil
	// 30 days of earlier releases, three of them failed
	for i := 0; i < 41; i++ {
		p := past{lead: float64(4 + (i*7)%29)}
		switch i {
		case 8:
			p.restore = 22
		case 19:
			p.restore = 47
		case 33:
			p.restore = 9
		}
		b.history = append(b.history, p)
	}
}
