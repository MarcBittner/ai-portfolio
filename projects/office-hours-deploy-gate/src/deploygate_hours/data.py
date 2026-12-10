"""Synthetic Spring Boot services of a dental practice platform, and a queue of changes waiting to ship."""

SERVICES = {
    "schedule-api": {"stack": "Java 21, Spring Boot", "owner": "scheduling team", "replicas": 6, "does": "front desks book and move appointments"},
    "chart-api": {"stack": "Java 21, Spring Boot", "owner": "clinical team", "replicas": 8, "does": "clinicians read and write patient charts"},
    "claims-worker": {"stack": "Java 21, Spring Boot queue worker", "owner": "billing team", "replicas": 3, "does": "sends insurance claims"},
}

# (time zone, hours ahead of Pacific, practices)
REGIONS = (("Eastern", 3, 420), ("Central", 2, 260), ("Mountain", 1, 90), ("Pacific", 0, 310), ("Hawaii", -2, 20))

PROPERTIES = """server.shutdown=graceful
management.endpoint.health.probes.enabled=true
spring.datasource.password=${DB_PASSWORD}
spring.datasource.hikari.maximum-pool-size=12
"""


def _change(cid, title, service, author, behaviour="healthy", sql="", properties=PROPERTIES, permissions=()):
    return {"id": cid, "title": title, "service": service, "author": author, "behaviour": behaviour,
            "facts": {"tests": True, "sql": sql, "properties": properties, "permissions": list(permissions)}}


CHANGES = {c["id"]: c for c in [
    _change("D-101", "Show the hygiene recall date on the day schedule", "schedule-api", "engineer",
            sql="ALTER TABLE patient ADD COLUMN recall_due date;"),
    _change("D-102", "Rename appointment.chair_no to operatory_id", "schedule-api", "engineer",
            sql="ALTER TABLE appointment RENAME COLUMN chair_no TO operatory_id;\nCREATE INDEX idx_appt_operatory ON appointment (operatory_id);",
            properties=PROPERTIES.replace("server.shutdown=graceful\n", "")),
    _change("D-103", "Show an insurance estimate on each appointment card", "schedule-api", "agent", behaviour="errors"),
    _change("D-104", "Raise the database connection pool for the morning rush", "chart-api", "engineer",
            properties=PROPERTIES.replace("pool-size=12", "pool-size=40")),
    _change("D-105", "Load the full chart history when a chart opens", "chart-api", "engineer", behaviour="leak"),
    _change("D-106", "Resend rejected insurance claims automatically", "claims-worker", "agent",
            properties=PROPERTIES + "claims.resend.enabled=true\n", permissions=["clearinghouse: submit claims for a practice"]),
    _change("D-107", "Upgrade the Spring Boot patch version", "claims-worker", "agent", behaviour="clearinghouse_outage"),
]}

LOGS = {
    "errors": [
        "schedule-api new  org.hibernate.LazyInitializationException: could not initialize proxy InsurancePlan - no Session",
        "schedule-api new  at com.example.schedule.AppointmentCardMapper.estimate(AppointmentCardMapper.java:58)",
        "schedule-api new  GET /appointments/day 500",
    ],
    "leak": [
        "chart-api new  java.lang.OutOfMemoryError: Java heap space while hydrating ChartHistory",
        "chart-api new  Last State: Terminated  Reason: OOMKilled  Exit Code: 137",
        "chart-api new  Back-off restarting failed container",
    ],
    "clearinghouse_outage": [
        "claims-worker new  clearinghouse responded 503 Service Unavailable",
        "claims-worker old  clearinghouse responded 503 Service Unavailable",
        "claims-worker old  retry budget exhausted for clearinghouse",
    ],
}
