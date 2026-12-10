package stack

import (
	"fmt"
	"slices"
	"strings"
)

type Row struct {
	Case string `json:"case"`
	Want string `json:"want"`
	Got  string `json:"got"`
	Pass bool   `json:"pass"`
}

type Report struct {
	Rows []Row `json:"rows"`
	Pass bool  `json:"pass"`
}

// Eval breaks the passing sample one way at a time and expects exactly that check, or that recovery, to answer.
func Eval() Report {
	base := Samples[1].Account
	breaks := []struct {
		name, want string
		edit       func(*Account)
	}{
		{"one private zone", "NET-AZ", func(a *Account) { a.PrivateSubnetAZs = []string{"us-west-2a", "us-west-2a"} }},
		{"no route out", "NET-EGRESS", func(a *Account) { a.NATGateway = false }},
		{"quota one GPU short", "GPU-QUOTA", func(a *Account) { a.GPUQuota = a.GPUsNeeded() - 1 }},
		{"wildcard on the installer", "IAM-LEAST", func(a *Account) { a.InstallerActions = []string{"s3:*"} }},
		{"provider key", "KMS", func(a *Account) { a.Encryption = "provider-default" }},
		{"public endpoint", "EXPOSE", func(a *Account) { a.PublicEndpoint = true }},
		{"mesh accepts plain text", "MTLS", func(a *Account) { a.MeshMTLS = "PERMISSIVE" }},
		{"nothing broken", "", func(*Account) {}},
	}
	rep := Report{Pass: true}
	add := func(name, want, got string) {
		rep.Rows = append(rep.Rows, Row{name, want, got, want == got})
		rep.Pass = rep.Pass && want == got
	}
	codes := func(a Account) string {
		var out []string
		for _, c := range Failed(Policy(a)) {
			out = append(out, c.Code)
		}
		return strings.Join(out, " ")
	}
	for _, b := range breaks {
		a := base
		a.PrivateSubnetAZs = slices.Clone(base.PrivateSubnetAZs)
		b.edit(&a)
		add("check: "+b.name, b.want, codes(a))
		if b.want != "" {
			add("fix: "+b.name, "", codes(Remediate(a)))
		}
	}
	for _, f := range Faults {
		c, err := Install(base, "eval", Hash(base))
		if err == nil {
			err = c.Inject(f)
		}
		if err != nil {
			add("fault: "+f, "healthy", err.Error())
			continue
		}
		add("detect: "+f, "degraded", c.Health().Verdict)
		c.Reconcile()
		add("recover: "+f, "healthy", c.Health().Verdict)
		add("settled: "+f, "0", fmt.Sprint(c.Reconcile()))
	}
	return rep
}
