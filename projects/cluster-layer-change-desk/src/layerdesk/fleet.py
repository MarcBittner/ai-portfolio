"""Invented fleet and its five config layers. Later layers win."""

CLOUDS = {"gcp": ["us-central1", "europe-west4"], "aws": ["us-east-1", "ap-southeast-1"]}
ENVS = ["dev", "staging", "prod"]
SUFFIXES = {"dev": "a", "staging": "a", "prod": "abcd"}
SIZES = {
    "gcp": {"standard-4": "n2-standard-4", "standard-8": "n2-standard-8", "standard-16": "n2-standard-16"},
    "aws": {"standard-4": "m6i.xlarge", "standard-8": "m6i.2xlarge", "standard-16": "m6i.4xlarge"},
}
SHORT = {"us-central1": "usc1", "europe-west4": "euw4", "us-east-1": "use1", "ap-southeast-1": "apse1"}
SCRAPE = ["kube-state-metrics", "cilium-agent", "ingress-nginx", "cert-manager", "coredns", "otel-collector"]


def clusters() -> list[dict]:
    return [
        {"name": f"{cloud}-{SHORT[region]}-{env}-{s}", "cloud": cloud, "region": region, "env": env}
        for env in ENVS
        for cloud, regions in CLOUDS.items()
        for region in regions
        for s in SUFFIXES[env]
    ]


BASE_LAYERS: dict[str, dict] = {
    "global": {
        "kubernetes.version": "1.31",
        "nodes.size": "standard-8",
        "nodes.disk_gb": 100,
        "nodes.min": 3,
        "nodes.max": 12,
        "network.policy": "default-deny",
        "obs.scrape": SCRAPE,
        "obs.scrape_interval": "30s",
        "alerts.nodes_not_ready": 1,
        "alerts.drop_rate": 50,
        "alerts.error_ratio_pct": 5,
        "alerts.cert_days": 14,
        "alerts.for": "10m",
    },
    "cloud:gcp": {"obs.scrape_interval": "30s"},
    "cloud:aws": {"nodes.disk_gb": 120},
    "environment:dev": {"nodes.size": "standard-4", "nodes.min": 1, "nodes.max": 4, "network.policy": "audit",
                        "alerts.for": "30m"},
    "environment:staging": {"nodes.min": 2, "nodes.max": 6},
    "environment:prod": {"nodes.max": 24, "alerts.error_ratio_pct": 2, "alerts.for": "5m"},
    "region:europe-west4": {"alerts.cert_days": 21},
    "region:ap-southeast-1": {"nodes.max": 16},
    "cluster:gcp-usc1-prod-b": {"nodes.size": "standard-16"},
    "cluster:aws-use1-prod-c": {"nodes.min": 8, "nodes.size": "standard-16"},
    "cluster:aws-apse1-prod-a": {"obs.scrape": [j for j in SCRAPE if j != "coredns"]},
    "cluster:gcp-euw4-prod-d": {"kubernetes.version": "1.30"},
}


def layer_names(c: dict) -> list[str]:
    return ["global", f"cloud:{c['cloud']}", f"environment:{c['env']}", f"region:{c['region']}", f"cluster:{c['name']}"]


def effective(layers: dict, c: dict) -> dict[str, tuple]:
    """key -> (value, layer that set it)"""
    out: dict[str, tuple] = {}
    for name in layer_names(c):
        for key, value in layers.get(name, {}).items():
            out[key] = (value, name)
    return out
