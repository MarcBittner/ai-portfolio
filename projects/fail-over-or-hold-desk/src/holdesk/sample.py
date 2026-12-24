from pathlib import Path

from .models import FIX_MINUTES, Scenario, Service

DATA = Path(__file__).parent / "data"


def sample() -> Scenario:
    return Scenario(
        title="BIG-IP pair at East lost one unit, the other runs at 97% CPU",
        now="2026-03-09T09:00:00", elapsed=26, repair=90, approval=5, dns=2, engineers=2, min_saving_pct=10,
        fix_minutes=dict(FIX_MINUTES),
        services=[
            Service(id="vpn", label="Remote access VPN", virtual="vs_vpn", east_users=9400, west_users=1100,
                    failing_pct=40, signins_per_min=300, licence=7500, sla_minutes=120,
                    needs=["broker"]),
            Service(id="broker", label="Zero trust broker", virtual="vs_ztna_broker", east_users=3900,
                    failing_pct=55, signins_per_min=400, sessions_per_server=1500, conns_per_user=4, sla_minutes=60),
            Service(id="gateway", label="Web gateway", virtual="vs_webgateway", east_users=16800, west_users=2400,
                    failing_pct=2, signins_per_min=2000, sessions_per_server=4000, conns_per_user=28, sla_minutes=120),
            Service(id="portal", label="Supplier portal", virtual="vs_supplier_portal", east_users=1250, west_users=300,
                    failing_pct=30, signins_per_min=150, sessions_per_server=700, conns_per_user=6, sla_minutes=120),
        ],
        east_conf=(DATA / "east.conf").read_text(), west_conf=(DATA / "west.conf").read_text(),
    )
