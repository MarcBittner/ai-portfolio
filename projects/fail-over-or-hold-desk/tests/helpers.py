from holdesk.models import Scenario


def conf(members=4, disabled=0, snat=2, cert=1798675200, waf=None, rule=False, extra=""):
    """One virtual, vs_a, with a pool, a SNAT pool and a certificate."""
    rows = "".join(
        f"        /Common/10.0.0.{i}:443 {{\n            address 10.0.0.{i}\n"
        + ("            session user-disabled\n            state user-down\n" if i > members - disabled else "")
        + "        }\n"
        for i in range(1, members + 1)
    )
    addresses = "".join(f"        /Common/10.0.1.{i}\n" for i in range(1, snat + 1))
    out = f"""ltm virtual /Common/vs_a {{
    destination /Common/192.0.2.1:443
    pool /Common/pool_a
    profiles {{
        /Common/cssl_a {{
            context clientside
        }}
    }}
    {"policies { /Common/l7_a { } }" if waf else ""}
    {"rules { /Common/irule_a }" if rule else ""}
    source-address-translation {{
        pool /Common/snat_a
        type snat
    }}
}}
ltm pool /Common/pool_a {{
    members {{
{rows}    }}
    monitor /Common/https
}}
ltm snatpool /Common/snat_a {{
    members {{
{addresses}    }}
}}
ltm profile client-ssl /Common/cssl_a {{
    cert-key-chain {{
        a {{
            cert /Common/a.crt
            key /Common/a.key
        }}
    }}
}}
sys file ssl-cert /Common/a.crt {{
    expiration-date {cert}
}}
"""
    if waf:
        out += f"""ltm policy /Common/l7_a {{
    rules {{
        default {{
            actions {{
                1 {{
                    asm
                    enable
                    policy /Common/waf_a
                }}
            }}
        }}
    }}
}}
asm policy /Common/waf_a {{
    active
    blocking-mode {waf}
}}
"""
    if rule:
        out += "ltm rule /Common/irule_a {\nwhen HTTP_REQUEST {\n    HTTP::header remove X-A\n}\n}\n"
    return out + extra


def service(**kw):
    base = {
        "id": "a", "label": "Service A", "virtual": "vs_a", "east_users": 1000, "west_users": 0, "failing_pct": 50,
        "signins_per_min": 100, "sessions_per_server": 500, "licence": None, "conns_per_user": 1, "sla_minutes": 60,
    }
    return base | kw


def scenario(services=None, **kw):
    base = {
        "now": "2026-03-09T09:00:00", "elapsed": 10, "repair": 60, "approval": 5, "dns": 2, "engineers": 1, "min_saving_pct": 10,
        "fix_minutes": {}, "services": services or [service()], "east_conf": conf(), "west_conf": conf(),
    }
    return Scenario(**(base | kw))
