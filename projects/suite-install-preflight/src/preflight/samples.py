_READY = {
    "platform": "aws", "source": "new", "ocp": "4.17", "workers": 6, "vcpu": 16, "ram_gb": 64, "zones": 3,
    "apps": ["manage", "health"], "users": 300, "rwo": True, "rwx": True, "database": "db2-11.5", "db_utf8": True,
    "db_tls": True, "kafka_brokers": 3, "kafka_tls": True, "cert_days": 320, "wildcard_dns": True,
    "identity": "saml", "backup_hours": 4, "rpo_hours": 4, "restore_test_days": 20, "monitoring": True,
    "rehearsed": False,
}

SAMPLES = {
    "water": {
        "label": "Water utility: upgrade, on site",
        "env": {**_READY, "platform": "on-prem", "source": "Maximo 7.6.1", "ocp": "4.14", "workers": 4, "zones": 1,
                "apps": ["manage", "monitor"], "users": 450, "database": "sqlserver-2017", "db_utf8": False,
                "kafka_brokers": 1, "kafka_tls": False, "cert_days": 21, "identity": "ldap", "backup_hours": 24,
                "restore_test_days": None, "monitoring": False},
    },
    "rail": {
        "label": "Rail operator: new install on Azure",
        "env": {**_READY, "platform": "azure", "apps": ["manage", "monitor", "mobile"], "users": 600, "workers": 6,
                "database": "sqlserver-2022", "cert_days": 75},
    },
    "solar": {"label": "Solar fleet: ready, AWS", "env": _READY},
}
