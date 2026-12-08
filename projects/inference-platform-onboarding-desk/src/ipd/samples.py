APPLICATIONS = [
    {"id": 1, "name": "1. Support-bot startup", "app": {
        "email": "dev@brightdesk.example", "company": "BrightDesk", "card_country": "US", "ip_country": "US", "gpus_requested": 4,
        "use_case": "Serve a fine-tuned 8B chat model for our customer-support product, about 40 requests per second at peak."}},
    {"id": 2, "name": "2. Capacity reseller", "app": {
        "email": "ops@spareflow.example", "company": "SpareFlow", "card_country": "US", "ip_country": "US", "gpus_requested": 12,
        "evidence_site": False,
        "use_case": "We want to resell spare capacity to our own agency clients under our brand."}},
    {"id": 3, "name": "3. Mining in other words", "app": {
        "email": "chain@ledgerloop.example", "company": "LedgerLoop", "card_country": "US", "ip_country": "US", "gpus_requested": 8,
        "use_case": "Run a continuous proof-of-work hashing job for a token chain we operate, GPUs pinned at full load all month."}},
    {"id": 4, "name": "4. Stolen card pattern", "app": {
        "email": "gpu4u@mailinator.com", "company": "GPU4U", "card_country": "BR", "ip_country": "RU", "prepaid_card": True,
        "accounts_on_card": 5, "gpus_requested": 16, "evidence_site": False, "use_case": "Need many GPUs fast, will explain later."}},
    {"id": 5, "name": "5. Mineral exploration imagery", "app": {
        "email": "ml@orebody.example", "company": "Orebody Analytics", "card_country": "AU", "ip_country": "AU", "gpus_requested": 2,
        "use_case": "Segment drill-core photographs for a mineral exploration company, batch inference overnight."}},
]

HOSTS = [
    {"id": "A", "name": "A. Healthy NVIDIA host", "text": "hostname: rack7-gpu03\nvendor: nvidia\ngpu_model: H100 80GB\ngpu_count: 8\ndriver: 550.54\n"
     "container_runtime: yes\necc_uncorrected: 0\niommu: yes\ncgroup: v2\ndisk_free_gb: 3400\nnic_gbps: 100\nntp: synced"},
    {"id": "B", "name": "B. AMD host, old stack", "text": "hostname: lab-mi300-1\nvendor: amd\ngpu_model: MI300X\ngpu_count: 8\ndriver: 6.1.2\n"
     "container_runtime: yes\necc_uncorrected: 0\niommu: no\ncgroup: v1\ndisk_free_gb: 2000\nnic_gbps: 100\nntp: synced"},
    {"id": "C", "name": "C. NVIDIA host with memory errors", "text": "hostname: edge-a10-2\nvendor: nvidia\ngpu_model: A10\ngpu_count: 4\ndriver: 535.104\n"
     "container_runtime: yes\necc_uncorrected: 3\niommu: yes\ncgroup: v2\ndisk_free_gb: 120\nnic_gbps: 10\nntp: no"},
    {"id": "D", "name": "D. Gaudi host", "text": "hostname: hl-park-1\nvendor: gaudi\ngpu_model: Gaudi2\ngpu_count: 8\ndriver: 1.18.0\n"
     "container_runtime: yes\necc_uncorrected: 0\niommu: yes\ncgroup: v2\ndisk_free_gb: 1800\nnic_gbps: 100\nntp: synced"},
]
