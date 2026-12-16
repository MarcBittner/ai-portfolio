package exchange

import "fmt"

type seedOffer struct {
	provider string
	gpu      string
	count    int
	region   string
	price    float64
	stock    int
	ic       string
}

var seedOffers = []seedOffer{
	{"cobaltline", "H100 SXM", 8, "us-east", 2.89, 5, "InfiniBand"},
	{"cobaltline", "H100 SXM", 8, "us-west", 2.95, 3, "InfiniBand"},
	{"cobaltline", "H200", 8, "us-east", 3.89, 2, "InfiniBand"},
	{"cobaltline", "A100 80GB", 8, "us-east", 1.69, 8, "NVLink"},
	{"cobaltline", "A100 80GB", 4, "us-west", 1.79, 6, "NVLink"},
	{"cobaltline", "L40S", 4, "us-west", 0.99, 10, "PCIe"},
	{"cobaltline", "B200", 8, "us-west", 5.79, 1, "InfiniBand"},
	{"cobaltline", "H100 SXM", 1, "us-east", 3.19, 12, "PCIe"},

	{"brackenfield", "H100 SXM", 8, "us-east", 2.39, 4, "InfiniBand"},
	{"brackenfield", "H100 SXM", 8, "eu-west", 2.59, 2, "InfiniBand"},
	{"brackenfield", "H200", 8, "eu-west", 3.59, 3, "InfiniBand"},
	{"brackenfield", "A100 80GB", 8, "eu-west", 1.49, 6, "NVLink"},
	{"brackenfield", "L40S", 8, "us-east", 0.89, 5, "Ethernet"},
	{"brackenfield", "MI300X", 8, "us-east", 2.29, 2, "InfiniBand"},
	{"brackenfield", "B200", 8, "eu-west", 5.49, 0, "InfiniBand"},
	{"brackenfield", "RTX 6000 Ada", 4, "us-east", 0.79, 9, "PCIe"},

	{"quillmoor", "H100 SXM", 8, "eu-west", 2.69, 3, "InfiniBand"},
	{"quillmoor", "H100 SXM", 4, "ap-south", 2.99, 4, "NVLink"},
	{"quillmoor", "H200", 8, "ap-south", 3.99, 2, "InfiniBand"},
	{"quillmoor", "A100 80GB", 8, "ap-south", 1.59, 5, "NVLink"},
	{"quillmoor", "L40S", 4, "eu-west", 0.95, 7, "PCIe"},
	{"quillmoor", "RTX 6000 Ada", 8, "eu-west", 0.85, 4, "PCIe"},
	{"quillmoor", "MI300X", 8, "ap-south", 2.39, 1, "InfiniBand"},
	{"quillmoor", "H100 SXM", 1, "eu-west", 3.29, 10, "PCIe"},

	{"tessarae", "H100 SXM", 8, "us-west", 2.45, 2, "InfiniBand"},
	{"tessarae", "H100 SXM", 8, "eu-west", 2.55, 1, "InfiniBand"},
	{"tessarae", "H200", 8, "us-west", 3.69, 1, "InfiniBand"},
	{"tessarae", "B200", 8, "us-west", 5.39, 2, "InfiniBand"},
	{"tessarae", "A100 80GB", 8, "us-west", 1.55, 4, "NVLink"},
	{"tessarae", "L40S", 4, "eu-west", 0.92, 6, "PCIe"},
	{"tessarae", "H200", 4, "eu-west", 3.79, 2, "NVLink"},
	{"tessarae", "H100 SXM", 4, "us-west", 2.65, 3, "NVLink"},

	{"harrowgate", "H100 SXM", 8, "us-east", 2.99, 20, "Ethernet"},
	{"harrowgate", "H100 SXM", 8, "ap-south", 3.09, 12, "InfiniBand"},
	{"harrowgate", "H200", 8, "us-east", 4.09, 8, "InfiniBand"},
	{"harrowgate", "B200", 8, "us-east", 5.99, 6, "InfiniBand"},
	{"harrowgate", "A100 80GB", 8, "us-east", 1.79, 16, "Ethernet"},
	{"harrowgate", "A100 80GB", 8, "ap-south", 1.85, 10, "NVLink"},
	{"harrowgate", "L40S", 8, "ap-south", 1.05, 12, "Ethernet"},
	{"harrowgate", "MI300X", 8, "us-east", 2.49, 5, "InfiniBand"},
}

func (s *Store) seed() {
	s.seq = 0
	s.listSeq = 0
	s.offerSeq = len(seedOffers)
	s.Instances, s.Requests, s.Offers, s.Listings = nil, nil, nil, nil
	s.Providers = []*Provider{
		{ID: "cobaltline", Name: "Cobaltline", Blurb: "Large US cloud, steady stock, 5 launches per window", Regions: []string{"us-east", "us-west"}, RateLimit: 5, BootMS: 4200, LeadDays: 7, MaxQty: 512, TermFactor: 1.0},
		{ID: "brackenfield", Name: "Brackenfield", Blurb: "Cheapest H100s, but its control plane is flaky", Regions: []string{"us-east", "eu-west"}, RateLimit: 4, BootMS: 6100, LeadDays: 14, MaxQty: 256, TermFactor: 1.2},
		{ID: "quillmoor", Name: "Quillmoor", Blurb: "EU and APAC specialist, small blocks", Regions: []string{"eu-west", "ap-south"}, RateLimit: 6, BootMS: 5200, LeadDays: 10, MaxQty: 128, TermFactor: 0.9},
		{ID: "tessarae", Name: "Tessarae", Blurb: "Cheap and fast to boot, but allows only 1 launch per window", Regions: []string{"us-west", "eu-west"}, RateLimit: 1, BootMS: 2900, LeadDays: 3, MaxQty: 64, TermFactor: 0.8},
		{ID: "harrowgate", Name: "Harrowgate", Blurb: "Deep stock, slow to deliver reserved blocks", Regions: []string{"us-east", "ap-south"}, RateLimit: 8, BootMS: 7400, LeadDays: 21, MaxQty: 1024, TermFactor: 1.4},
		{ID: "myfleet", Name: "My fleet", Regions: []string{"us-east", "us-west", "eu-west", "ap-south"}, RateLimit: 99, BootMS: 1500, Hidden: true},
	}
	for i, so := range seedOffers {
		o := &Offer{
			ID: fmt.Sprintf("off_%02d", i+1), ProviderID: so.provider, GPU: so.gpu, Count: so.count,
			Region: so.region, PriceHr: so.price, Stock: so.stock, Interconnect: so.ic,
		}
		o.Provider = s.provider(so.provider).Name
		s.refresh(o)
		s.Offers = append(s.Offers, o)
	}
	s.Clusters = []*Cluster{
		{ID: "orchard-east", Name: "orchard-east", Site: "Cobaltline us-east", GPU: "H100 SXM", GPUs: 64, Idle: 14, IdleHours: 1120, Region: "us-east", AskPrice: 1.85},
		{ID: "marlow-eu", Name: "marlow-eu", Site: "Quillmoor eu-west", GPU: "A100 80GB", GPUs: 40, Idle: 12, IdleHours: 842, Region: "eu-west", AskPrice: 1.05},
		{ID: "denver-onsite", Name: "denver-onsite", Site: "On-site, Denver", GPU: "H200", GPUs: 24, Idle: 6, IdleHours: 310, Restricted: true, Region: "us-west", AskPrice: 2.4},
		{ID: "sandbox-west", Name: "sandbox-west", Site: "Tessarae us-west", GPU: "L40S", GPUs: 16, Idle: 8, IdleHours: 505, Region: "us-west", AskPrice: 0.6},
	}
	s.addListing("cobaltline", "A100 80GB", 8, "us-east", "NVLink", 1.19, "provider")
	s.addListing("quillmoor", "H100 SXM", 8, "eu-west", "InfiniBand", 1.89, "provider")
}
