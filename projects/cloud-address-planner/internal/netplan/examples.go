package netplan

// SampleFleet is invented; legacy-billing overlaps on purpose.
const SampleFleet = `# name            cloud  node-range      pod-range        peered-with
hub-us            aws    10.0.0.0/20     -                prod-east,prod-eu
prod-east         aws    10.0.16.0/20    100.64.0.0/14    legacy-billing
prod-eu           azure  10.1.0.0/20     100.68.0.0/15
analytics         gcp    10.2.0.0/22     100.70.0.0/16
legacy-billing    azure  10.0.24.0/22    -
`

// Scenario is one broken or healthy path to start from.
type Scenario struct {
	ID    string `json:"id"`
	Title string `json:"title"`
	Text  string `json:"text"`
}

// Scenarios are invented.
var Scenarios = []Scenario{
	{"return", "Azure: the reply never comes back", `packet 10.1.0.20 10.2.0.9 tcp 443 1400
link 1500
rule source out 100 allow any any 0.0.0.0/0
route source 10.2.0.0/22 peering
rule dest in 200 allow tcp 443 10.1.0.0/20
route dest 0.0.0.0/0 internet
`},
	{"priority", "A deny rule wins over your allow", `packet 10.0.16.30 10.1.0.12 tcp 5432 1200
link 1500
rule source out 100 allow any any 0.0.0.0/0
route source 10.1.0.0/20 vpn
rule dest in 300 allow tcp 5432 10.0.16.0/20
rule dest in 200 deny any any 10.0.0.0/8
route dest 10.0.0.0/8 vpn
`},
	{"mtu", "Pings work, large transfers hang", `packet 100.64.3.7 10.1.0.12 tcp 443 1450
link 1500 vxlan ipsec
rule source out 100 allow any any 0.0.0.0/0
route source 10.1.0.0/20 vpn
rule dest in 100 allow tcp 443 100.64.0.0/14
route dest 100.64.0.0/14 vpn
`},
	{"asym", "A firewall sees only one direction", `packet 10.0.16.30 10.2.0.9 tcp 8080 900
link 1500
rule source out 100 allow any any 0.0.0.0/0
route source 10.0.0.0/8 peering
route source 10.2.0.0/22 appliance
rule dest in 100 allow tcp 8080 10.0.16.0/20
route dest 10.0.16.0/20 peering
`},
}
