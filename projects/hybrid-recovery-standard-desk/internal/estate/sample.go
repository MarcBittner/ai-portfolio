package estate

// Sample is an invented lender: services on Azure plus one company data centre.
func Sample() Estate {
	return Estate{
		Locations: []Location{
			{ID: "eastus2", Name: "Azure East US 2"},
			{ID: "centralus", Name: "Azure Central US"},
			{ID: "dc1", Name: "Company data centre"},
		},
		Components: []Component{
			{ID: "aks-lending", Name: "Lending Kubernetes cluster", Kind: "Kubernetes", Location: "eastus2", RestoreMinutes: 180, BackupMinutes: 1440, TestedDaysAgo: 210},
			{ID: "sql-loans", Name: "Loan application database", Kind: "SQL database", Location: "eastus2", ZoneRedundant: true, RestoreMinutes: 150, BackupMinutes: 10, TestedDaysAgo: 40},
			{ID: "sql-payments", Name: "Payments database", Kind: "SQL database", Location: "eastus2", ZoneRedundant: true, Replica: "centralus", FailoverMinutes: 20, RestoreMinutes: 120, BackupMinutes: 5, TestedDaysAgo: 140},
			{ID: "kv-shared", Name: "Shared key vault", Kind: "Key vault", Location: "eastus2", ZoneRedundant: true, RestoreMinutes: 90, BackupMinutes: 1440, TestedDaysAgo: -1},
			{ID: "st-docs", Name: "Borrower document storage", Kind: "Storage account", Location: "eastus2", RestoreMinutes: 300, BackupMinutes: 240, TestedDaysAgo: 60},
			{ID: "vpn-dc1", Name: "Site-to-site VPN gateway", Kind: "VPN gateway", Location: "eastus2", RestoreMinutes: 120, BackupMinutes: 0, TestedDaysAgo: 30},
			{ID: "core-ledger", Name: "Loan ledger server", Kind: "Virtual machine", Location: "dc1", RestoreMinutes: 480, BackupMinutes: 1440, TestedDaysAgo: 400},
			{ID: "report-db", Name: "Reporting database", Kind: "SQL database", Location: "centralus", RestoreMinutes: 600, BackupMinutes: 1440, TestedDaysAgo: 100},
		},
		Services: []Service{
			{ID: "origination", Name: "Loan origination", Tier: 1, Owner: "Lending engineering", Needs: []string{"aks-lending", "sql-loans", "kv-shared", "st-docs"}},
			{ID: "payments", Name: "Borrower payments", Tier: 1, Owner: "Servicing", Needs: []string{"aks-lending", "sql-payments", "kv-shared", "vpn-dc1", "core-ledger"}},
			{ID: "bank-portal", Name: "Partner bank portal", Tier: 2, Owner: "Capital markets", Needs: []string{"aks-lending", "st-docs", "kv-shared"}},
			{ID: "reporting", Name: "Regulatory reporting", Tier: 3, Owner: "Risk", Needs: []string{"report-db", "vpn-dc1", "core-ledger"}},
		},
	}
}
