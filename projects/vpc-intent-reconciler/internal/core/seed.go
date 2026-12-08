package core

func r(kind, id string, kv ...string) Res {
	a := map[string]string{}
	for i := 0; i+1 < len(kv); i += 2 {
		a[kv[i]] = kv[i+1]
	}
	return Res{kind, id, a}
}

func vpc(id, tenant, cidr string) Res {
	return r("vpc", id, "tenant", tenant, "cidr", cidr, "domain", "global-1")
}

func rule(sg, vpcID, port, src string) Res {
	return r("rule", sg+":tcp:"+port+":"+src, "vpc", vpcID, "sg", sg, "proto", "tcp", "port", port, "source", src)
}

// Seed returns the intent and the fabric as an operator would find them: one hand-added rule,
// one leaked BGP prefix, two missing resources, one orphan and one intent item that is unsafe.
func Seed() (desired, observed State) {
	common := []Res{
		vpc("vpc-acme-prod", "acme", "10.1.0.0/16"),
		vpc("vpc-acme-dev", "acme", "10.2.0.0/16"),
		vpc("vpc-globex", "globex", "10.3.0.0/16"),
		vpc("vpc-shared-svc", "shared", "10.100.0.0/16"),
		r("subnet", "sn-web", "vpc", "vpc-acme-prod", "cidr", "10.1.1.0/24", "az", "az1"),
		r("subnet", "sn-app", "vpc", "vpc-acme-prod", "cidr", "10.1.2.0/24", "az", "az1"),
		r("subnet", "sn-dev", "vpc", "vpc-acme-dev", "cidr", "10.2.1.0/24", "az", "az1"),
		r("peering", "peer-acme-prod-shared-svc", "a", "vpc-acme-prod", "b", "vpc-shared-svc", "approved", "acme,shared"),
		rule("web-sg", "vpc-acme-prod", "443", "0.0.0.0/0"),
		rule("bastion-sg", "vpc-acme-prod", "22", "203.0.113.0/24"),
		r("bgp", "bgp-edge-2", "vpc", "vpc-globex", "asn", "65020", "prefixes", "10.3.0.0/16", "max", "4"),
	}
	desired, observed = FromList(common), FromList(common)
	for _, x := range []Res{
		r("subnet", "sn-db", "vpc", "vpc-acme-prod", "cidr", "10.1.3.0/24", "az", "az2"),
		rule("db-sg", "vpc-acme-prod", "5432", "10.1.2.0/24"),
		r("peering", "peer-acme-prod-acme-dev", "a", "vpc-acme-prod", "b", "vpc-acme-dev", "approved", "acme"),
		r("peering", "peer-acme-prod-globex", "a", "vpc-acme-prod", "b", "vpc-globex", "approved", "acme"),
		r("bgp", "bgp-edge-1", "vpc", "vpc-acme-prod", "asn", "65010", "prefixes", "10.1.0.0/16", "max", "4"),
	} {
		desired.Put(x)
	}
	observed.Put(r("bgp", "bgp-edge-1", "vpc", "vpc-acme-prod", "asn", "65010", "prefixes", "10.1.0.0/16,10.3.0.0/16", "max", "4"))
	observed.Put(rule("bastion-sg", "vpc-acme-prod", "22", "0.0.0.0/0"))
	observed.Put(r("subnet", "sn-old", "vpc", "vpc-acme-prod", "cidr", "10.1.9.0/24", "az", "az1"))
	return
}
