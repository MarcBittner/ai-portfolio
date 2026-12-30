"""Made-up customer platform used as the starting scenario."""

SCENARIO = {
    "pools": [
        {"name": "onprem-large", "model": "llama-3.1-70b-instruct", "external": False, "min_replicas": 3,
         "max_replicas": 4, "tokens_per_s": 900, "startup_min": 6, "usd_per_replica_hour": 9.5, "usd_per_m_tokens": 0},
        {"name": "onprem-small", "model": "llama-3.1-8b-instruct", "external": False, "min_replicas": 2,
         "max_replicas": 3, "tokens_per_s": 900, "startup_min": 3, "usd_per_replica_hour": 2.4, "usd_per_m_tokens": 0},
        {"name": "cloud-burst", "model": "hosted-large", "external": True, "min_replicas": 1,
         "max_replicas": 1, "tokens_per_s": 1500, "startup_min": 0, "usd_per_replica_hour": 0, "usd_per_m_tokens": 3.0},
    ],
    "tenants": [
        {"name": "claims-review", "restricted": True, "priority": 2, "requests_per_min": 150, "input_tokens": 1800,
         "output_tokens": 500, "rpm_limit": 240, "hour_token_budget": 30_000_000, "repeat_share": 0.05,
         "cache": True, "route": ["onprem-large", "onprem-small", "cloud-burst"]},
        {"name": "support-assistant", "restricted": False, "priority": 1, "requests_per_min": 240, "input_tokens": 900,
         "output_tokens": 250, "rpm_limit": 400, "hour_token_budget": 30_000_000, "repeat_share": 0.3,
         "cache": True, "route": ["onprem-small", "cloud-burst"]},
        {"name": "code-helper", "restricted": False, "priority": 3, "requests_per_min": 90, "input_tokens": 2500,
         "output_tokens": 600, "rpm_limit": 130, "hour_token_budget": 30_000_000, "repeat_share": 0.1,
         "cache": True, "route": ["onprem-large", "cloud-burst"]},
    ],
    "drill": {"pool": "onprem-large", "replicas_lost": 3, "start_min": 20, "end_min": 40,
              "surge_tenant": "support-assistant", "surge_factor": 1.8},
    "enforce_data_boundary": True,
}
