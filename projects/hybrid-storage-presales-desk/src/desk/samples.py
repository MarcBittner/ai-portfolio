"""Invented opportunities."""

from .model import Discovery

SAMPLES: dict[str, Discovery] = {
    "studio": Discovery(customer="Northwind Studios", industry="Media and entertainment", workload="file_services", cloud="aws", protocols=["SMB", "NFS"], capacity_tb=800, growth_pct=35,
                        hot_pct=30, read_gbps=8, daily_change_tb=4, sites=3, link_gbps=10, rpo_hours=4, rto_hours=24, restore_tb=60, retention_years=3, budget_owner="VP Post Production", decision_date="2027-03-31"),
    "hospital": Discovery(customer="Lakeside Health", industry="Healthcare", workload="backup_archive", cloud="azure", protocols=["SMB", "S3"], capacity_tb=2400, growth_pct=20,
                          hot_pct=8, read_gbps=3, daily_change_tb=12, sites=2, link_gbps=5, rpo_hours=12, rto_hours=48, restore_tb=300, retention_years=10, budget_owner="CIO", decision_date="2027-06-30"),
    "biotech": Discovery(customer="Helix Bio", industry="Life sciences", workload="ai_ml", cloud="gcp", protocols=["NFS", "S3"], capacity_tb=1200, growth_pct=60,
                         hot_pct=45, read_gbps=40, daily_change_tb=6, sites=2, link_gbps=25, rpo_hours=8, rto_hours=24, restore_tb=100, retention_years=5, budget_owner="Head of Research Computing", decision_date="2027-02-28"),
    "retail": Discovery(customer="Cobalt Retail", industry="Retail", workload="analytics", cloud="oci", protocols=["S3"], capacity_tb=500, growth_pct=25, sites=1, budget_owner=""),
}
