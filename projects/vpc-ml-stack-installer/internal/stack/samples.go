package stack

type Sample struct {
	ID      string  `json:"id"`
	Title   string  `json:"title"`
	Account Account `json:"account"`
}

var Samples = []Sample{
	{"fresh", "A fresh account, as the customer hands it over", Account{
		Customer: "Northwind Insurance (fictional)", Cloud: "aws", Region: "us-east-1",
		PrivateSubnetAZs: []string{"us-east-1a"}, VPCEndpoints: []string{"s3"}, GPUQuota: 4,
		InstallerActions: []string{"eks:*", "iam:*", "s3:CreateBucket"}, Encryption: "provider-default",
		PublicEndpoint: true, MeshMTLS: "PERMISSIVE",
		Models: []Model{{"chat-8b", 1, 3}, {"claims-70b", 4, 2}, {"embedder", 1, 1}},
	}},
	{"ready", "A prepared account (control: every check passes)", Account{
		Customer: "Contoso Health (fictional)", Cloud: "aws", Region: "us-west-2",
		PrivateSubnetAZs: []string{"us-west-2a", "us-west-2b"}, NATGateway: true, VPCEndpoints: []string{}, GPUQuota: 16,
		InstallerActions: []string{"eks:CreateCluster", "s3:CreateBucket"}, Encryption: "customer-managed",
		MeshMTLS: "STRICT", Models: []Model{{"chat-8b", 1, 4}, {"summarizer-13b", 2, 2}},
	}},
}
