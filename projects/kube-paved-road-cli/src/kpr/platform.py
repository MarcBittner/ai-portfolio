"""The platform team's standards, prices and tenant quotas. All figures are synthetic."""

AVAILABILITY = (99.5, 99.9, 99.95, 99.99)
MIN_REPLICAS = {99.5: 2, 99.9: 3, 99.95: 4, 99.99: 6}
MAX_SINGLE_REGION = 99.95

PRICE = {"cpu_core": 29.0, "memory_gb": 3.9, "gpu": 730.0, "lb_public": 41.0, "lb_internal": 18.0, "telemetry_replica": 6.0}
PLATFORM_OVERHEAD = 0.15
CROSS_ZONE = 0.05
RPS_PER_CORE = 150
HEADROOM = 1.3

TEAMS = {
    "checkout": {"cpu_quota": 96, "cpu_used": 40, "gpu_quota": 0, "gpu_used": 0},
    "search": {"cpu_quota": 128, "cpu_used": 96, "gpu_quota": 0, "gpu_used": 0},
    "ml-ranking": {"cpu_quota": 160, "cpu_used": 60, "gpu_quota": 16, "gpu_used": 12},
    "growth": {"cpu_quota": 32, "cpu_used": 20, "gpu_quota": 0, "gpu_used": 0},
}
